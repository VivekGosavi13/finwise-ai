"""Natural-language assistant.

Design: the backend (never the model) retrieves and calculates every figure.
  1. parse_intent()  - deterministic intent + parameters (optionally LLM-assisted for unknown questions, schema-validated)
  2. run_tool()      - deterministic data retrieval / calculation
  3. render()        - deterministic plain-language answer (always available: fallback mode)
  4. narrate()       - OPTIONAL LLM rewrite using only the computed facts; rejected if it contains numbers not in the facts
Only aggregated figures and category names are sent to an external provider; no names, emails or transaction descriptions.
"""
import json
import logging
import re
from datetime import date, timedelta
from decimal import Decimal

from apps.core.utils import add_months, month_end, month_start, pct, q
from apps.finance.models import Account, Category, Transaction

from . import providers

logger = logging.getLogger(__name__)

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items()) if k != "may"})
MONTHS["sept"] = 9
INTENTS = ["spend_total", "income_total", "top_category", "savings", "compare_months", "category_spend",
           "income_vs_expense", "reduce_expenses", "budget_status", "goal_status", "biggest_transactions",
           "health_score", "anomalies", "subscriptions", "balance", "unknown"]
DISCRETIONARY = {"Food", "Shopping", "Entertainment", "Travel", "Subscriptions"}


# ---------------------------------------------------------------- period handling

def month_for_name(name, today, explicit_year=None):
    m = MONTHS[name]
    year = explicit_year or today.year
    d = date(year, m, 1)
    if not explicit_year and d > month_start(today):
        d = date(year - 1, m, 1)
    return d


def parse_period(text, today):
    """Return dict {start, end, label} from phrases; None if no explicit period found."""
    t = text.lower()
    this_m = month_start(today)
    if "last month" in t or "previous month" in t:
        s = add_months(this_m, -1)
        return {"start": s, "end": month_end(s), "label": s.strftime("%B %Y")}
    if "this month" in t or "so far" in t:
        return {"start": this_m, "end": today, "label": f"{this_m:%B %Y} (so far)"}
    if "last year" in t:
        return {"start": date(today.year - 1, 1, 1), "end": date(today.year - 1, 12, 31), "label": str(today.year - 1)}
    if "this year" in t or "year to date" in t or "ytd" in t:
        return {"start": date(today.year, 1, 1), "end": today, "label": f"{today.year} (year to date)"}
    if "this week" in t:
        s = today - timedelta(days=today.weekday())
        return {"start": s, "end": today, "label": "this week"}
    if "today" in t:
        return {"start": today, "end": today, "label": "today"}
    m = re.search(r"last (\d{1,3}) (day|week|month)s?", t)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        days = n * {"day": 1, "week": 7, "month": 30}[unit]
        return {"start": today - timedelta(days=days - 1), "end": today, "label": f"the last {n} {unit}{'s' if n != 1 else ''}"}
    months = months_mentioned(t, today)
    if len(months) == 1:
        s = months[0]
        return {"start": s, "end": min(month_end(s), today) if s == this_m else month_end(s), "label": s.strftime("%B %Y")}
    if "all time" in t or "overall" in t or "ever" in t:
        return {"start": date(1990, 1, 1), "end": today, "label": "all time"}
    return None


def months_mentioned(t, today):
    found = []
    for m in re.finditer(r"\b(january|february|march|april|may|june|july|august|september|sept|october|november|december|"
                         r"jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\b(?:\s+(20\d{2}))?", t):
        d = month_for_name(m.group(1), today, int(m.group(2)) if m.group(2) else None)
        if d not in found:
            found.append(d)
    return found


def default_period(today):
    s = month_start(today)
    return {"start": s, "end": today, "label": f"{s:%B %Y} (so far)"}


# ---------------------------------------------------------------- intent parsing
def find_category(text, user):
    t = text.lower()
    cats = list(Category.objects.filter(user=user, type="expense"))
    aliases = {"eating out": "Food", "restaurants": "Food", "dining": "Food", "fuel": "Transportation", "transport": "Transportation",
               "travel": "Travel", "grocery": "Groceries", "medical": "Healthcare", "health": "Healthcare", "bills": "Utilities",
               "subscription": "Subscriptions", "fun": "Entertainment"}
    for c in sorted(cats, key=lambda c: -len(c.name)):
        if re.search(rf"\b{re.escape(c.name.lower())}\b", t) and c.name != "Other":
            return c
    for alias, name in aliases.items():
        if alias in t:
            hit = next((c for c in cats if c.name == name), None)
            if hit:
                return hit
    return None


def parse_intent(question, user, today=None):
    today = today or date.today()
    t = question.lower().strip()
    cat = find_category(t, user)
    period = parse_period(t, today)
    months = months_mentioned(t, today)
    intent = {"name": "unknown", "period": period, "category": cat.id if cat else None, "months": []}

    if re.search(r"\b(compare|comparison|versus|vs\.?|difference between)\b", t) or (len(months) == 2 and "between" in t):
        if len(months) >= 2:
            intent.update(name="compare_months", months=sorted(months[:2]))
        else:
            intent.update(name="compare_months", months=[add_months(month_start(today), -1), month_start(today)])
    elif re.search(r"\b(reduce|cut|lower|decrease|trim|save more|cut back|spend less|cheaper)\b", t) and re.search(r"\b(expenses?|spend|spending|costs?|bills|budget|money)\b", t):
        intent.update(name="reduce_expenses")
    elif re.search(r"\b(more than i (earn|make)|overspend|living beyond|spend(ing)? more than)\b", t) or ("income" in t and "expense" in t):
        intent.update(name="income_vs_expense")
    elif re.search(r"\b(unusual|anomal|suspicious|strange|odd)\b", t):
        intent.update(name="anomalies")
    elif re.search(r"\b(health score|financial health)\b", t):
        intent.update(name="health_score")
    elif re.search(r"\bsubscriptions?\b", t) and not cat or "recurring" in t:
        intent.update(name="subscriptions")
    elif re.search(r"\bgoals?\b", t):
        intent.update(name="goal_status")
    elif re.search(r"\bbudgets?\b", t):
        intent.update(name="budget_status")
    elif re.search(r"\b(biggest|largest|highest|top|most expensive)\b.*\b(transactions?|purchases?|expenses?|payments?)\b", t) and "categor" not in t:
        intent.update(name="biggest_transactions")
    elif re.search(r"\b(biggest|largest|highest|top|most)\b.*\b(categor|spending|expense)", t) or "where does my money go" in t:
        intent.update(name="top_category")
    elif re.search(r"\b(net worth|total balance|balances?|how much (money )?do i have)\b", t):
        intent.update(name="balance")
    elif re.search(r"\b(save|saved|savings|saving)\b", t):
        intent.update(name="savings")
    elif cat and re.search(r"\b(spend|spent|on|cost|expense)", t):
        intent.update(name="category_spend")
    elif re.search(r"\b(spend|spent|expenses?|spending|paid)\b", t):
        intent.update(name="spend_total")
    elif re.search(r"\b(earn|earned|income|salary|made|make)\b", t):
        intent.update(name="income_total")
    return intent


def validate_llm_intent(raw, user, today):
    """Strictly validate an LLM-proposed intent against the allowed schema."""
    try:
        data = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
    except (AttributeError, ValueError):
        return None
    name = data.get("intent")
    if name not in INTENTS or name == "unknown":
        return None
    intent = {"name": name, "period": None, "category": None, "months": []}
    p = data.get("period")
    if isinstance(p, str):
        intent["period"] = parse_period(p.replace("_", " "), today)
    cname = data.get("category")
    if isinstance(cname, str):
        c = Category.objects.filter(user=user, type="expense", name__iexact=cname.strip()).first()
        intent["category"] = c.id if c else None
    for mo in data.get("months") or []:
        try:
            y, m = str(mo).split("-")[:2]
            d = date(int(y), int(m), 1)
            if 1990 <= d.year <= 2100:
                intent["months"].append(d)
        except (ValueError, TypeError):
            pass
    intent["months"] = intent["months"][:2]
    if name == "compare_months" and len(intent["months"]) < 2:
        intent["months"] = [add_months(month_start(today), -1), month_start(today)]
    return intent


# ---------------------------------------------------------------- tools (deterministic)
def _sum(user, ttype, start, end, category=None):
    from django.db.models import Sum
    qs = Transaction.objects.filter(user=user, type=ttype, date__gte=start, date__lte=end)
    if category:
        qs = qs.filter(category_id=category)
    return q(qs.aggregate(s=Sum("amount"))["s"])


def run_tool(user, intent, today=None):
    from apps.analytics import services as an
    from apps.budgets.services import budget_status
    from apps.finance.services import total_balance
    from apps.savings.models import SavingsGoal
    from apps.savings.services import goal_progress
    today = today or date.today()
    name = intent["name"]
    period = intent.get("period") or default_period(today)
    s, e = period["start"], period["end"]
    f = {"intent": name, "period_label": period["label"], "start": s, "end": e}
    if name == "spend_total":
        t = an.totals(user, s, e)
        n_exp = Transaction.objects.filter(user=user, type="expense", date__gte=s, date__lte=e).count()
        f.update(expense=t["expense"], transactions=n_exp, top=an.category_breakdown(user, s, e)[:3])
    elif name == "income_total":
        f.update(income=an.totals(user, s, e)["income"])
    elif name == "savings":
        t = an.totals(user, s, e)
        f.update(income=t["income"], expense=t["expense"], savings=t["savings"], savings_rate=t["savings_rate"])
    elif name == "income_vs_expense":
        t = an.totals(user, s, e)
        f.update(income=t["income"], expense=t["expense"], difference=t["savings"], spending_more=t["expense"] > t["income"],
                 savings_rate=t["savings_rate"])
    elif name == "top_category":
        cats = an.category_breakdown(user, s, e)
        f.update(categories=[{"name": c["name"], "total": c["total"], "percent": c["percent"]} for c in cats[:5]])
    elif name == "category_spend":
        cat = Category.objects.filter(user=user, pk=intent["category"]).first()
        total = _sum(user, "expense", s, e, cat.id if cat else None)
        all_exp = an.totals(user, s, e)["expense"]
        f.update(category=cat.name if cat else "Unknown", total=total, share_of_spending=pct(total, all_exp))
    elif name == "compare_months":
        m1, m2 = intent["months"]
        c1, c2 = an.category_breakdown(user, m1, month_end(m1)), an.category_breakdown(user, m2, month_end(m2))
        t1, t2 = an.totals(user, m1, month_end(m1)), an.totals(user, m2, month_end(m2))
        d1, d2 = {c["name"]: c["total"] for c in c1}, {c["name"]: c["total"] for c in c2}
        names = sorted(set(d1) | set(d2), key=lambda n: -(d1.get(n, 0) + d2.get(n, 0)))
        rows = [{"name": n, "first": d1.get(n, q(0)), "second": d2.get(n, q(0)), "change": d2.get(n, q(0)) - d1.get(n, q(0))}
                for n in names[:6]]
        f.update(first_label=m1.strftime("%B %Y"), second_label=m2.strftime("%B %Y"), first_expense=t1["expense"],
                 second_expense=t2["expense"], expense_change=t2["expense"] - t1["expense"],
                 expense_change_percent=pct(t2["expense"] - t1["expense"], t1["expense"]), first_income=t1["income"],
                 second_income=t2["income"], rows=rows, period_label=f"{m1:%B %Y} vs {m2:%B %Y}")
    elif name == "biggest_transactions":
        rows = Transaction.objects.filter(user=user, type="expense", date__gte=s, date__lte=e).select_related("category").order_by("-amount")[:5]
        f.update(transactions=[{"date": t.date, "amount": t.amount, "category": t.category.name if t.category else "Uncategorised"} for t in rows])
        f["_descriptions"] = {i: t.description for i, t in enumerate(rows)}  # local only; stripped before LLM
    elif name == "budget_status":
        bs = budget_status(user, month_start(today))
        f.update(period_label=f"{month_start(today):%B %Y}", overall=bs["overall"] and {k: bs["overall"][k] for k in ("amount", "spent", "remaining", "percent", "status")},
                 categories=[{"name": c["category_name"], "amount": c["amount"], "spent": c["spent"], "remaining": c["remaining"],
                              "percent": c["percent"], "status": c["status"]} for c in bs["categories"]])
    elif name == "goal_status":
        goals = [(g, goal_progress(g, today)) for g in SavingsGoal.objects.filter(user=user, is_archived=False)]
        f.update(goals=[{"name": g.name, "target": g.target_amount, "saved": p["current_amount"], "percent": p["percent"],
                         "remaining": p["remaining_amount"], "estimated_completion": p["estimated_completion"]} for g, p in goals])
    elif name == "health_score":
        h = an.health_score(user, today)
        f.update(score=h["score"], label=h["label"], components=[{"name": c["name"], "score": c["score"], "detail": c["detail"]} for c in h["components"]])
    elif name == "anomalies":
        f.update(items=[{"date": a["date"], "amount": a["amount"], "category": a["category"], "ratio": a["ratio"]} for a in an.detect_anomalies(user, today)[:5]])
    elif name == "subscriptions":
        sub = an.subscription_summary(user, today)
        f.update(monthly_total=sub["monthly_total"], yearly_total=sub["yearly_total"], count=len([i for i in sub["items"] if i["is_active"]]),
                 items=[{"name": i["description"], "monthly": i["monthly_equivalent"]} for i in sub["items"] if i["is_active"]][:8],
                 detected=len(sub["suggestions"]))
    elif name == "balance":
        f.update(total_balance=total_balance(user))
    elif name == "reduce_expenses":
        ref = an.reference_month(user, today)
        changes = an.category_change(user, ref)
        sub = an.subscription_summary(user, today)
        t = an.totals(user, ref, month_end(ref))
        ideas = []
        for c in changes:
            if c["name"] in DISCRETIONARY and c["current"] > 0:
                ideas.append({"category": c["name"], "current": c["current"], "saving_if_cut_10_percent": q(c["current"] * Decimal("0.10"))})
        f.update(period_label=ref.strftime("%B %Y"), total_expense=t["expense"], top_categories=[{"name": c["name"], "current": c["current"], "previous": c["previous"], "change_percent": c["change_percent"]} for c in changes[:4]],
                 discretionary_ideas=ideas[:4], subscriptions_monthly=sub["monthly_total"], untracked_recurring=[{"name": x["description"], "monthly": x["monthly_cost"]} for x in sub["suggestions"][:3]],
                 over_budget=[c["category_name"] for c in budget_status(user, ref)["categories"] if c["status"] == "exceeded"])
    return f


# ---------------------------------------------------------------- deterministic rendering
def money(x, cur):
    return f"{cur} {Decimal(x):,.2f}"


def render(facts, cur):
    n = facts["intent"]
    p = facts["period_label"]
    if n == "unknown":
        return ("I can answer questions about your spending, income, savings, budgets, goals, subscriptions and unusual transactions. "
                "Try: \"How much did I spend this month?\", \"What is my biggest expense category?\", or "
                "\"Compare my spending between October and November\".")
    if n == "spend_total":
        txt = f"You spent {money(facts['expense'], cur)} in {p} across {facts['transactions']} transaction(s)."
        if facts["top"]:
            txt += " Biggest categories: " + ", ".join(f"{c['name']} ({money(c['total'], cur)})" for c in facts["top"]) + "."
        return txt
    if n == "income_total":
        return f"Your income for {p} is {money(facts['income'], cur)}."
    if n == "savings":
        rate = f" That is a savings rate of {facts['savings_rate']}%." if facts["savings_rate"] is not None else ""
        verb = "saved" if facts["savings"] >= 0 else "overspent by"
        return (f"In {p} you earned {money(facts['income'], cur)} and spent {money(facts['expense'], cur)}, so you {verb} "
                f"{money(abs(facts['savings']), cur)}.{rate}")
    if n == "income_vs_expense":
        if facts["income"] == 0 and facts["expense"] == 0:
            return f"I found no income or expenses for {p}."
        if facts["spending_more"]:
            return (f"Yes. In {p} you spent {money(facts['expense'], cur)} but earned {money(facts['income'], cur)}, "
                    f"a shortfall of {money(abs(facts['difference']), cur)}.")
        return (f"No. In {p} you earned {money(facts['income'], cur)} and spent {money(facts['expense'], cur)}, "
                f"leaving {money(facts['difference'], cur)}.")
    if n == "top_category":
        if not facts["categories"]:
            return f"I found no expenses for {p}."
        top = facts["categories"][0]
        rest = ", ".join(f"{c['name']} ({money(c['total'], cur)})" for c in facts["categories"][1:4])
        return (f"Your biggest expense category in {p} is {top['name']} at {money(top['total'], cur)} ({top['percent']}% of spending)."
                + (f" Next: {rest}." if rest else ""))
    if n == "category_spend":
        share = f" That is {facts['share_of_spending']}% of your total spending." if facts["share_of_spending"] is not None else ""
        return f"You spent {money(facts['total'], cur)} on {facts['category']} in {p}.{share}"
    if n == "compare_months":
        ch = facts["expense_change"]
        direction = "more" if ch > 0 else "less" if ch < 0 else "the same"
        pc = f" ({abs(facts['expense_change_percent'])}%)" if facts["expense_change_percent"] is not None and ch != 0 else ""
        txt = (f"You spent {money(facts['first_expense'], cur)} in {facts['first_label']} and {money(facts['second_expense'], cur)} "
               f"in {facts['second_label']}, {direction if ch == 0 else money(abs(ch), cur) + ' ' + direction}{pc}.")
        moved = sorted(facts["rows"], key=lambda r: -abs(r["change"]))[:3]
        moved = [r for r in moved if r["change"] != 0]
        if moved:
            txt += " Biggest changes: " + ", ".join(f"{r['name']} {'+' if r['change'] > 0 else '-'}{money(abs(r['change']), cur)}" for r in moved) + "."
        return txt
    if n == "biggest_transactions":
        if not facts["transactions"]:
            return f"I found no expenses for {p}."
        descs = facts.get("_descriptions", {})
        return f"Your largest expenses in {p}: " + "; ".join(
            f"{money(t['amount'], cur)} on {t['date']:%d %b} ({descs.get(i) or t['category']})" for i, t in enumerate(facts["transactions"])) + "."
    if n == "budget_status":
        if not facts["overall"] and not facts["categories"]:
            return "You have no budgets set for this month yet. Open the Budgets page to create one or apply a recommendation."
        parts = []
        if facts["overall"]:
            o = facts["overall"]
            parts.append(f"Overall you have used {o['percent']}% of your {money(o['amount'], cur)} budget ({money(o['remaining'], cur)} remaining).")
        flagged = [c for c in facts["categories"] if c["status"] != "ok"]
        if flagged:
            parts.append("Watch: " + ", ".join(f"{c['name']} ({c['percent']}%)" for c in flagged) + ".")
        elif facts["categories"]:
            parts.append("All category budgets are within limits.")
        return " ".join(parts)
    if n == "goal_status":
        if not facts["goals"]:
            return "You have no active savings goals yet."
        return "Your goals: " + "; ".join(f"{g['name']}: {money(g['saved'], cur)} of {money(g['target'], cur)} ({g['percent']}%)" for g in facts["goals"]) + "."
    if n == "health_score":
        if facts["score"] is None:
            return "I need more data (income, expenses, accounts) before I can compute a financial health score."
        return (f"Your financial health score is {facts['score']} out of 100 ({facts['label']}). "
                + " ".join(f"{c['name']}: {c['detail']}." for c in facts["components"]))
    if n == "anomalies":
        if not facts["items"]:
            return "I did not find any transactions that stand out from your usual spending recently."
        return ("These transactions are worth a look (they are unusual for you, not confirmed problems): "
                + "; ".join(f"{money(i['amount'], cur)} in {i['category']} on {i['date']:%d %b} ({i['ratio']}x typical)" for i in facts["items"]) + ".")
    if n == "subscriptions":
        if not facts["count"]:
            return "You are not tracking any active subscriptions yet." + (f" I noticed {facts['detected']} recurring-looking expense(s) you could track." if facts["detected"] else "")
        return (f"You have {facts['count']} active subscription(s) costing about {money(facts['monthly_total'], cur)} per month "
                f"({money(facts['yearly_total'], cur)} per year).")
    if n == "balance":
        return f"Your total balance across active accounts is {money(facts['total_balance'], cur)}."
    if n == "reduce_expenses":
        if not facts["total_expense"]:
            return f"I need some recorded expenses for {p} before I can suggest where to cut back."
        tips = []
        for c in facts["top_categories"][:3]:
            ch = f", up {c['change_percent']}% from the previous month" if c["change_percent"] and c["change_percent"] > 0 else ""
            tips.append(f"{c['name']} is one of your biggest categories at {money(c['current'], cur)}{ch}.")
        for i in facts["discretionary_ideas"][:2]:
            tips.append(f"Trimming {i['category']} by 10% would free up about {money(i['saving_if_cut_10_percent'], cur)} a month.")
        if facts["subscriptions_monthly"] and facts["subscriptions_monthly"] > 0:
            tips.append(f"Your subscriptions cost about {money(facts['subscriptions_monthly'], cur)} a month; review ones you rarely use.")
        for r in facts["untracked_recurring"][:2]:
            tips.append(f"'{r['name']}' recurs roughly every month (about {money(r['monthly'], cur)}); worth reviewing.")
        if facts["over_budget"]:
            tips.append("You exceeded budgets for: " + ", ".join(facts["over_budget"]) + ".")
        return f"Based on {p} (total spending {money(facts['total_expense'], cur)}): " + " ".join(tips) + " This is informational, not professional financial advice."
    return ""


# ---------------------------------------------------------------- LLM narration + validation
NUM_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(\s*%)?")


def _collect_numbers(obj, out):
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float, Decimal)):
        out.add(float(obj))
    elif isinstance(obj, str):
        for m in NUM_RE.finditer(obj):
            out.add(float(m.group(1).replace(",", "")))
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_numbers(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _collect_numbers(v, out)
    elif isinstance(obj, date):
        _collect_numbers(obj.isoformat(), out)
        out.update({float(obj.day), float(obj.year)})


def numbers_are_grounded(text, facts):
    """Every figure the model writes must match a figure in the computed facts (2dp tolerance).
    Bare small integers (<=31, counts and day numbers) and 4-digit years are allowed."""
    allowed = set()
    _collect_numbers(facts, allowed)
    for m in NUM_RE.finditer(text):
        val = float(m.group(1).replace(",", ""))
        has_pct = bool(m.group(2))
        pre = text[max(0, m.start() - 4):m.start()]
        near_currency = bool(re.search(r"[$€£₹]|[A-Z]{3}\s?$", pre))
        if val == int(val) and 2000 <= val <= 2100:
            continue
        if not has_pct and not near_currency and val == int(val) and val <= 31:
            continue
        if not any(abs(val - a) <= 0.011 or (abs(val - round(a)) < 1e-9) or abs(val - round(a, 1)) < 1e-9 for a in allowed):
            return False
    return True


def _jsonable(o):
    if isinstance(o, Decimal):
        return float(o)
    if isinstance(o, date):
        return o.isoformat()
    raise TypeError


def llm_facts_payload(facts):
    clean = {k: v for k, v in facts.items() if not k.startswith("_")}
    return json.dumps(clean, default=_jsonable)


NARRATE_SYSTEM = (
    "You are FinWise AI, a careful personal-finance assistant. Answer the user's question using ONLY the numbers in the FACTS JSON. "
    "Never calculate new amounts, never estimate, never invent transactions or figures. If the facts do not contain the answer, say so. "
    "Write 2-5 plain sentences, no markdown tables, no headings. Include the currency code when quoting amounts. "
    "Where relevant, add one practical, non-judgemental tip. This is informational only and not professional financial advice."
)


def narrate(provider, question, facts, currency):
    user_msg = f"Currency: {currency}\nQuestion: {question}\nFACTS: {llm_facts_payload(facts)}"
    return provider.complete(NARRATE_SYSTEM, user_msg, max_tokens=400)


PLAN_SYSTEM = (
    "Classify the user's personal-finance question. Reply with ONLY a JSON object: "
    '{"intent": one of ' + json.dumps(INTENTS[:-1]) + ', "period": one of ["this month","last month","this year","last year","all time"] or null, '
    '"category": a spending category name or null, "months": ["YYYY-MM", ...] or []}. If it is not a finance question about the user\'s data, use {"intent":"unknown"}.'
)


def answer_question(user, question, today=None):
    today = today or date.today()
    question = (question or "").strip()[:500]
    cur = user.profile.currency
    provider = providers.get_provider()
    intent = parse_intent(question, user, today)
    if intent["name"] == "unknown" and provider:
        try:
            planned = validate_llm_intent(provider.complete(PLAN_SYSTEM, question, max_tokens=150), user, today)
            if planned:
                intent = planned
        except providers.LLMError as exc:
            logger.warning("LLM planner failed: %s", exc)
    facts = run_tool(user, intent, today)
    base_answer = render(facts, cur)
    answer, mode, note = base_answer, "fallback", None
    status = providers.provider_status()
    if provider and intent["name"] != "unknown":
        try:
            text = narrate(provider, question, facts, cur)
            if text and numbers_are_grounded(text, {k: v for k, v in facts.items() if not k.startswith("_")}):
                answer, mode = text, "ai"
            else:
                note = "The AI reply was discarded because it contained figures not in your data; showing the calculated answer."
        except providers.LLMError as exc:
            logger.warning("LLM narration failed: %s", exc)
            note = "The AI provider was unavailable; showing the calculated answer."
    elif not provider:
        note = status["label"]
    public_facts = json.loads(json.dumps({k: v for k, v in facts.items() if not k.startswith("_")}, default=_jsonable))
    return {"answer": answer, "mode": mode, "provider": provider.name if (provider and mode == "ai") else None,
            "intent": intent["name"], "note": note, "data": public_facts,
            "disclaimer": "Informational only; not professional financial advice."}


# ---------------------------------------------------------------- monthly narrative
SUMMARY_SYSTEM = (
    "You write a friendly monthly financial summary for the user. Use ONLY the figures in the FACTS JSON; never calculate or invent numbers. "
    "Structure as short paragraphs titled in plain text: Income and spending, Savings, Patterns, What went well, Areas to improve, Next month targets. "
    "Keep under 250 words, no markdown symbols. Informational only; not professional financial advice."
)


def template_summary(data, cur):
    lines = [f"Income and spending: you earned {money(data['income'], cur)} and spent {money(data['expense'], cur)} in {data['month']:%B %Y}."]
    sr = f" (a savings rate of {data['savings_rate']}%)" if data["savings_rate"] is not None else ""
    lines.append(f"Savings: you {'saved' if data['savings'] >= 0 else 'overspent by'} {money(abs(data['savings']), cur)}{sr}.")
    if data["top_categories"]:
        lines.append("Patterns: top categories were " + ", ".join(f"{c['name']} ({money(c['current'], cur)})" for c in data["top_categories"][:3]) + ".")
    lines.append("What went well: " + (" ".join(data["positives"]) if data["positives"] else "Keep tracking consistently to reveal positive trends."))
    lines.append("Areas to improve: " + (" ".join(data["improvements"]) if data["improvements"] else "Nothing stands out this month."))
    if data["next_month_targets"]:
        lines.append("Next month targets: " + "; ".join(f"{t['label']} {money(t['value'], cur)}" for t in data["next_month_targets"]) + ".")
    return "\n\n".join(lines)


def build_monthly_summary(user, month, today=None):
    from apps.analytics.services import month_summary
    cur = user.profile.currency
    data = month_summary(user, month, today)
    narrative, mode, prov = template_summary(data, cur), "fallback", ""
    provider = providers.get_provider()
    if provider:
        try:
            payload = json.dumps(json.loads(json.dumps(data, default=_jsonable)))
            text = provider.complete(SUMMARY_SYSTEM, f"Currency: {cur}\nFACTS: {payload}", max_tokens=600)
            if text and numbers_are_grounded(text, data):
                narrative, mode, prov = text, "ai", provider.name
        except providers.LLMError as exc:
            logger.warning("LLM summary failed: %s", exc)
    return data, narrative, mode, prov
