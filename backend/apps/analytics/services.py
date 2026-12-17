"""Deterministic financial calculations. Every number shown in the app or sent to the AI comes from here."""
import statistics
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth

from apps.core.utils import add_months, month_end, month_start, pct, q
from apps.finance.models import Account, Category, RecurringTransaction, Transaction, normalize_description
from apps.finance.services import account_balances, monthly_equivalent, total_balance


# ---------------------------------------------------------------- basic aggregates
def totals(user, start, end):
    agg = Transaction.objects.filter(user=user, date__gte=start, date__lte=end).aggregate(
        income=Sum("amount", filter=Q(type="income")), expense=Sum("amount", filter=Q(type="expense")),
        count=Count("id", filter=~Q(type="transfer")))
    income, expense = q(agg["income"]), q(agg["expense"])
    savings = income - expense
    return {"income": income, "expense": expense, "savings": savings, "savings_rate": pct(savings, income),
            "transaction_count": agg["count"]}


def category_breakdown(user, start, end, txn_type="expense"):
    rows = (Transaction.objects.filter(user=user, type=txn_type, date__gte=start, date__lte=end)
            .values("category_id", "category__name", "category__color", "category__icon")
            .annotate(total=Sum("amount"), count=Count("id")).order_by("-total"))
    grand = sum((r["total"] for r in rows), Decimal("0"))
    return [{"category": r["category_id"], "name": r["category__name"] or "Uncategorised",
             "color": r["category__color"] or "#94A3B8", "icon": r["category__icon"] or "tag",
             "total": q(r["total"]), "count": r["count"], "percent": pct(r["total"], grand)} for r in rows]


def cashflow(user, start, end, granularity=None):
    if granularity is None:
        granularity = "day" if (end - start).days <= 62 else "month"
    trunc = TruncDay("date") if granularity == "day" else TruncMonth("date")
    rows = (Transaction.objects.filter(user=user, date__gte=start, date__lte=end).exclude(type="transfer")
            .annotate(bucket=trunc).values("bucket")
            .annotate(income=Sum("amount", filter=Q(type="income")), expense=Sum("amount", filter=Q(type="expense")))
            .order_by("bucket"))
    data = {r["bucket"]: r for r in rows}
    out, cur = [], start if granularity == "day" else month_start(start)
    while cur <= end:
        r = data.get(cur)
        inc, exp = q(r["income"]) if r else q(0), q(r["expense"]) if r else q(0)
        out.append({"date": cur, "label": cur.strftime("%d %b") if granularity == "day" else cur.strftime("%b %Y"),
                    "income": inc, "expense": exp, "net": inc - exp})
        cur = cur + timedelta(days=1) if granularity == "day" else add_months(cur, 1)
    return granularity, out


def monthly_series(user, months, today=None):
    today = today or date.today()
    start = add_months(month_start(today), -(months - 1))
    return cashflow(user, start, month_end(today), "month")[1]


def category_change(user, month, min_prev=Decimal("0"), through=None):
    """Per-category expense for `month` vs the previous month. With `through` (a date inside `month`) the
    comparison is like-for-like: day 1..N of this month against day 1..N of the previous month."""
    prev_m = add_months(month, -1)
    cur_end, prev_end = month_end(month), month_end(prev_m)
    if through:
        cur_end = min(through, cur_end)
        prev_end = prev_m.replace(day=min(cur_end.day, prev_end.day))
    cur = {c["category"]: c for c in category_breakdown(user, month, cur_end)}
    prev = {c["category"]: c for c in category_breakdown(user, prev_m, prev_end)}
    rows = []
    for cid in set(cur) | set(prev):
        c, p = cur.get(cid), prev.get(cid)
        c_total, p_total = c["total"] if c else q(0), p["total"] if p else q(0)
        rows.append({"category": cid, "name": (c or p)["name"], "current": c_total, "previous": p_total,
                     "change": c_total - p_total, "change_percent": pct(c_total - p_total, p_total) if p_total > min_prev else None})
    return sorted(rows, key=lambda r: -r["current"])


def reference_month(user, today=None):
    """Last COMPLETE month if it has any activity, else the current month. Avoids unfair partial-month comparisons."""
    today = today or date.today()
    last = add_months(month_start(today), -1)
    if Transaction.objects.filter(user=user, date__gte=last, date__lte=month_end(last)).exists():
        return last
    return month_start(today)


# ---------------------------------------------------------------- emergency fund / net worth
def emergency_fund(user, today=None, target_months=6):
    today = today or date.today()
    start = add_months(month_start(today), -3)
    end = month_end(add_months(month_start(today), -1))
    exp = Transaction.objects.filter(user=user, type="expense", date__gte=start, date__lte=end).aggregate(s=Sum("amount"))["s"]
    months_with = Transaction.objects.filter(user=user, type="expense", date__gte=start, date__lte=end).dates("date", "month").count()
    avg = q(Decimal(exp or 0) / months_with) if months_with else q(0)
    balances = account_balances(user)
    liquid = q(sum((balances[a.id] for a in Account.objects.filter(user=user, is_archived=False)
                    .exclude(type__in=["credit_card", "investment"])), Decimal("0")))
    target = q(avg * target_months)
    return {"average_monthly_expense": avg, "target_months": target_months, "target_amount": target,
            "liquid_balance": liquid, "months_covered": float(round(liquid / avg, 1)) if avg > 0 else None,
            "shortfall": max(q(target - liquid), q(0))}


def net_worth_trend(user, months=12, today=None):
    today = today or date.today()
    out = []
    active = list(Account.objects.filter(user=user, is_archived=False).values_list("id", flat=True))
    for i in range(months - 1, -1, -1):
        m = add_months(month_start(today), -i)
        as_of = min(month_end(m), today)
        bal = account_balances(user, as_of)
        out.append({"label": m.strftime("%b %Y"), "net_worth": q(sum((bal[a] for a in active), Decimal("0")))})
    return out


# ---------------------------------------------------------------- health score
def health_score(user, today=None):
    """Transparent 0-100 score. Each component is scored 0-100; components without data are excluded
    and the remaining weights are re-normalised."""
    from apps.budgets.services import budget_status
    from apps.savings.models import SavingsGoal
    from apps.savings.services import goal_progress
    today = today or date.today()
    this_m = month_start(today)
    last_m = add_months(this_m, -1)
    ref = reference_month(user, today)  # last complete month, so partial months never distort the score
    t = totals(user, ref, month_end(ref))
    comps = []

    if t["income"] > 0:
        rate = t["savings_rate"]
        comps.append(("savings_rate", "Savings rate", 30, max(0, min(100, rate / 20 * 100)),
                      f"{rate}% of income saved (20%+ scores full marks)"))
    ef = emergency_fund(user, today)
    if ef["months_covered"] is not None:
        comps.append(("emergency_fund", "Emergency fund", 25, max(0, min(100, ef["months_covered"] / 6 * 100)),
                      f"Liquid balance covers {ef['months_covered']} months of expenses (6+ scores full marks)"))
    bs = budget_status(user, ref)
    rows = ([bs["overall"]] if bs["overall"] else []) + bs["categories"]
    if rows:
        within = sum(1 for r in rows if r["status"] != "exceeded")
        comps.append(("budget_adherence", "Budget adherence", 20, within / len(rows) * 100,
                      f"{within} of {len(rows)} budgets within limit"))
    prev_start = add_months(ref, -3)
    prev = totals(user, prev_start, month_end(add_months(ref, -1)))
    prev_months = Transaction.objects.filter(user=user, type="expense", date__gte=prev_start,
                                             date__lte=month_end(add_months(ref, -1))).dates("date", "month").count()
    if prev_months and t["expense"] > 0:
        avg_prev = prev["expense"] / prev_months
        change = float((t["expense"] - avg_prev) / avg_prev * 100) if avg_prev > 0 else 0
        score = 100 if change <= 0 else max(0, 100 - change * 4)  # +25% vs average -> 0
        comps.append(("spending_trend", "Spending trend", 15, score,
                      f"Spending is {abs(round(change, 1))}% {'below' if change <= 0 else 'above'} your recent monthly average"))
    goals = [g for g in SavingsGoal.objects.filter(user=user, is_archived=False)]
    if goals:
        avg_pct = sum(goal_progress(g, today)["percent"] for g in goals) / len(goals)
        comps.append(("goals_progress", "Savings goals", 10, avg_pct, f"Average goal progress is {round(avg_pct)}%"))
    total_w = sum(c[2] for c in comps)
    if not total_w:
        return {"score": None, "label": "Not enough data", "components": [], "reference_month": ref}
    score = round(sum(c[2] * c[3] for c in comps) / total_w)
    label = "Excellent" if score >= 80 else "Good" if score >= 65 else "Fair" if score >= 45 else "Needs attention"
    return {"score": score, "label": label, "reference_month": ref,
            "components": [{"key": k, "name": n, "weight": round(w / total_w * 100), "score": round(s), "detail": d}
                           for k, n, w, s, d in comps]}


# ---------------------------------------------------------------- unusual transactions
def detect_anomalies(user, today=None, days=60):
    """Flag expenses well above the user's own history for that category. These are items to REVIEW, not fraud."""
    today = today or date.today()
    recent = list(Transaction.objects.filter(user=user, type="expense", date__gte=today - timedelta(days=days),
                                             date__lte=today).select_related("category"))
    hist = defaultdict(list)  # category -> [(id, amount)] over the last 13 months
    for tid, cid, amt in Transaction.objects.filter(user=user, type="expense", date__gte=today - timedelta(days=395),
                                                    date__lte=today).values_list("id", "category_id", "amount"):
        hist[cid].append((tid, float(amt)))
    flagged = []
    for t in recent:
        h = [a for tid, a in hist.get(t.category_id, []) if tid != t.id]  # leave-one-out baseline
        amt = float(t.amount)
        if len(h) >= 5:
            mean, sd, med = statistics.mean(h), statistics.pstdev(h), statistics.median(h)
            threshold = max(mean + 2.5 * sd, 2 * med)
            if med > 0 and amt > threshold:
                flagged.append({"id": t.id, "date": t.date, "description": t.description, "amount": t.amount,
                                "category": t.category.name if t.category else "Uncategorised",
                                "typical_amount": q(med), "ratio": round(amt / med, 1),
                                "reason": f"About {round(amt / med, 1)}x your typical {t.category.name if t.category else 'expense'} "
                                          f"purchase ({q(med)})."})
    flagged.sort(key=lambda x: -(x["ratio"] or 0))
    return flagged[:20]


# ---------------------------------------------------------------- subscriptions / recurring detection
def detect_recurring_patterns(user, today=None):
    """Find expenses that repeat monthly (same description, 3+ distinct months, similar amount) but are not yet tracked."""
    today = today or date.today()
    start = add_months(month_start(today), -6)
    groups = defaultdict(list)
    for t in Transaction.objects.filter(user=user, type="expense", date__gte=start, recurring__isnull=True).select_related("category"):
        norm = normalize_description(t.description)
        if norm:
            groups[norm].append(t)
    tracked = {normalize_description(r.description) for r in RecurringTransaction.objects.filter(user=user)}
    found = []
    for norm, txns in groups.items():
        months = {(t.date.year, t.date.month) for t in txns}
        if len(months) < 3 or norm in tracked:
            continue
        amounts = [float(t.amount) for t in txns]
        med = statistics.median(amounts)
        if med > 0 and all(abs(a - med) / med <= 0.15 for a in amounts):
            last = max(txns, key=lambda t: t.date)
            found.append({"description": last.description, "amount": q(med), "months_seen": len(months),
                          "category": last.category_id, "category_name": last.category.name if last.category else None,
                          "last_date": last.date, "account": last.account_id,
                          "monthly_cost": q(med)})
    return sorted(found, key=lambda x: -x["monthly_cost"])[:15]


def subscription_summary(user, today=None):
    subs = RecurringTransaction.objects.filter(user=user, is_subscription=True).select_related("category", "account")
    items, monthly = [], Decimal("0")
    for s in subs:
        m = monthly_equivalent(s.amount, s.frequency)
        if s.is_active:
            monthly += m
        items.append({"id": s.id, "description": s.description, "amount": s.amount, "frequency": s.frequency,
                      "monthly_equivalent": m, "next_run_date": s.next_run_date, "is_active": s.is_active,
                      "category_name": s.category.name, "account_name": s.account.name})
    return {"monthly_total": q(monthly), "yearly_total": q(monthly * 12), "items": items,
            "suggestions": detect_recurring_patterns(user, today)}


# ---------------------------------------------------------------- month summary & insights
def month_summary(user, month, today=None):
    from apps.budgets.services import budget_status
    from apps.savings.models import GoalContribution
    month = month_start(month)
    prev = add_months(month, -1)
    cur_t, prev_t = totals(user, month, month_end(month)), totals(user, prev, month_end(prev))
    changes = category_change(user, month)
    bs = budget_status(user, month)
    budget_rows = ([dict(name="Overall", **{k: bs["overall"][k] for k in ("amount", "spent", "percent", "status")})]
                   if bs["overall"] else []) + [
        {"name": c["category_name"], "amount": c["amount"], "spent": c["spent"], "percent": c["percent"], "status": c["status"]}
        for c in bs["categories"]]
    goal_net = Decimal("0")
    for c in GoalContribution.objects.filter(goal__user=user, date__gte=month, date__lte=month_end(month)):
        goal_net += c.amount if c.kind == "deposit" else -c.amount
    # last 3 months average expenses for target
    hist = [totals(user, add_months(month, -i), month_end(add_months(month, -i)))["expense"] for i in (1, 2, 3)]
    hist = [h for h in hist if h > 0]
    avg3 = q(sum(hist, Decimal("0")) / len(hist)) if hist else None

    is_partial = month_end(month) > (today or date.today())
    positives, improvements = [], []
    if cur_t["savings_rate"] is not None and cur_t["savings_rate"] >= 20:
        positives.append(f"You saved {cur_t['savings_rate']}% of your income.")
    if not is_partial and prev_t["savings_rate"] is not None and cur_t["savings_rate"] is not None and cur_t["savings_rate"] > prev_t["savings_rate"]:
        positives.append(f"Your savings rate improved from {prev_t['savings_rate']}% to {cur_t['savings_rate']}%.")
    if not is_partial and prev_t["expense"] > 0 and cur_t["expense"] < prev_t["expense"]:
        positives.append(f"Total spending fell by {q(prev_t['expense'] - cur_t['expense'])} versus the previous month.")
    ok_budgets = [b for b in budget_rows if b["status"] == "ok"]
    if budget_rows and len(ok_budgets) == len(budget_rows):
        positives.append("You stayed within every budget.")
    for c in (category_change(user, month, through=today) if is_partial else changes):
        if c["change_percent"] is not None and c["change_percent"] >= 15 and c["change"] >= 20:
            improvements.append(f"{c['name']} spending rose {c['change_percent']}% (+{c['change']}).")
    for b in budget_rows:
        if b["status"] == "exceeded":
            improvements.append(f"{b['name']} budget exceeded ({b['spent']} of {b['amount']}).")
    if cur_t["income"] > 0 and cur_t["expense"] > cur_t["income"]:
        improvements.append("You spent more than you earned this month.")
    targets = []
    if avg3:
        targets.append({"label": "Keep total spending at or below", "value": q(avg3 * Decimal("0.95"))})
    if cur_t["income"] > 0:
        targets.append({"label": "Save at least", "value": q(cur_t["income"] * Decimal("0.20")), "note": "20% of this month's income"})
    return {"month": month, "is_partial": is_partial, "income": cur_t["income"], "expense": cur_t["expense"], "savings": cur_t["savings"],
            "savings_rate": cur_t["savings_rate"], "previous": prev_t, "top_categories": changes[:5],
            "budgets": budget_rows, "goal_contributions_net": q(goal_net), "positives": positives,
            "improvements": improvements, "next_month_targets": targets,
            "unusual_transactions": len([a for a in detect_anomalies(user, month_end(month)) if month <= a["date"] <= month_end(month)])}


def insights(user, today=None):
    """Rule-based, data-backed insights. Every message is generated from computed figures only."""
    from apps.budgets.services import budget_status
    today = today or date.today()
    this_m = month_start(today)
    out = []
    last_m = add_months(this_m, -1)
    t_now = totals(user, this_m, today)
    for c in category_change(user, this_m, through=today):
        if c["change_percent"] is None or abs(c["change"]) < 10:
            continue
        if c["change_percent"] >= 15:
            out.append({"type": "category_increase", "severity": "warning", "title": f"{c['name']} spending is up",
                        "message": f"You spent {c['change_percent']}% more on {c['name']} this month so far this month ({c['current']} vs {c['previous']} over the same days last month)."})
        elif c["change_percent"] <= -15 and today.day >= 15 and c["current"] > 0:  # early-month dips are noise
            out.append({"type": "category_decrease", "severity": "positive", "title": f"{c['name']} spending is down",
                        "message": f"Your {c['name']} spending decreased by {abs(c['change_percent'])}% compared with the same days last month ({c['current']} vs {c['previous']})."})
    bs = budget_status(user, this_m)
    for b in ([bs["overall"] and {**bs["overall"], "category_name": "overall"}] if bs["overall"] else []) + bs["categories"]:
        if b["status"] == "exceeded":
            out.append({"type": "budget_exceeded", "severity": "warning", "title": f"{b['category_name'].title()} budget exceeded",
                        "message": f"You have spent {b['spent']} against a {b['amount']} {b['category_name']} budget ({b['percent']}%)."})
        elif b["status"] == "warning":
            out.append({"type": "budget_warning", "severity": "warning", "title": f"Approaching {b['category_name']} budget",
                        "message": f"You have used {b['percent']}% of your {b['category_name']} budget; {b['remaining']} remains."})
    lm, lm2 = totals(user, last_m, month_end(last_m)), totals(user, add_months(last_m, -1), month_end(add_months(last_m, -1)))
    if lm["savings_rate"] is not None and lm2["savings_rate"] is not None and lm["savings_rate"] - lm2["savings_rate"] >= 3:
        out.append({"type": "savings_improved", "severity": "positive", "title": f"Savings rate improved in {last_m:%B}",
                    "message": f"Your savings rate was {lm['savings_rate']}% in {last_m:%B} versus {lm2['savings_rate']}% the month before."})
    if t_now["income"] > 0 and t_now["expense"] > t_now["income"]:
        out.append({"type": "overspending", "severity": "warning", "title": "Spending exceeds income",
                    "message": f"You have spent {t_now['expense']} against {t_now['income']} of income this month."})
    subs = subscription_summary(user, today)
    if subs["monthly_total"] > 0:
        out.append({"type": "subscriptions", "severity": "info", "title": "Subscription costs",
                    "message": f"Your active subscriptions cost about {subs['monthly_total']} per month ({subs['yearly_total']} per year)."})
    for s in subs["suggestions"][:2]:
        out.append({"type": "recurring_detected", "severity": "info", "title": f"Recurring expense: {s['description']}",
                    "message": f"'{s['description']}' appeared in {s['months_seen']} recent months at about {s['amount']}. Consider tracking it as a recurring payment."})
    for a in detect_anomalies(user, today)[:3]:
        out.append({"type": "unusual", "severity": "info", "title": "Unusual transaction to review",
                    "message": f"{a['description'] or a['category']} on {a['date']} ({a['amount']}) is {a['ratio']}x your typical {a['category']} expense. This is just worth a look, not a fraud alert."})
    order = {"warning": 0, "positive": 1, "info": 2}
    return sorted(out, key=lambda i: order[i["severity"]])


# ---------------------------------------------------------------- calendar
def calendar_data(user, month, today=None):
    from apps.finance.services import upcoming_occurrences
    today = today or date.today()
    start, end = month_start(month), month_end(month)
    days = defaultdict(lambda: {"income": q(0), "expense": q(0), "count": 0, "upcoming": []})
    for t in Transaction.objects.filter(user=user, date__gte=start, date__lte=end).exclude(type="transfer"):
        d = days[t.date.isoformat()]
        d["income" if t.type == "income" else "expense"] += t.amount
        d["count"] += 1
    horizon = max(1, (end - today).days) if end >= today else 0
    if horizon:
        for u in upcoming_occurrences(user, horizon, today):
            if start <= u["date"] <= end:
                days[u["date"].isoformat()]["upcoming"].append(
                    {"description": u["description"], "amount": u["amount"], "type": u["type"]})
    return {"month": start, "days": dict(days)}
