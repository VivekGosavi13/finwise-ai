import math
from decimal import Decimal

from django.db.models import Sum

from apps.core.utils import add_months, month_end, month_start, pct, q
from apps.finance.models import Category, Transaction

from .models import Budget


def spending_by_category(user, start, end):
    rows = (Transaction.objects.filter(user=user, type="expense", date__gte=start, date__lte=end)
            .values("category_id").annotate(s=Sum("amount")))
    return {r["category_id"]: q(r["s"]) for r in rows}


def status_for(percent, warn_at):
    if percent is None:
        return "ok"
    if percent >= 100:
        return "exceeded"
    if percent >= warn_at:
        return "warning"
    return "ok"


def budget_status(user, month, today=None):
    """Spending vs budget for a month, with comparison against the previous month."""
    month = month_start(month)
    warn_at = user.profile.budget_warning_percent
    spent = spending_by_category(user, month, month_end(month))
    prev_month = add_months(month, -1)
    prev_spent = spending_by_category(user, prev_month, month_end(prev_month))
    total_spent = q(sum(spent.values(), Decimal("0")))
    prev_total = q(sum(prev_spent.values(), Decimal("0")))
    cats = {c.id: c for c in Category.objects.filter(user=user, type="expense")}
    budgets = list(Budget.objects.filter(user=user, month=month).select_related("category"))
    overall = next((b for b in budgets if b.category_id is None), None)
    items = []
    for b in sorted((b for b in budgets if b.category_id), key=lambda b: b.category.name):
        s = spent.get(b.category_id, q(0))
        p = pct(s, b.amount)
        items.append({"id": b.id, "category": b.category_id, "category_name": b.category.name,
                      "category_color": b.category.color, "category_icon": b.category.icon,
                      "amount": b.amount, "spent": s, "remaining": q(b.amount - s), "percent": p,
                      "status": status_for(p, warn_at), "previous_spent": prev_spent.get(b.category_id, q(0))})
    overall_item = None
    if overall:
        p = pct(total_spent, overall.amount)
        overall_item = {"id": overall.id, "amount": overall.amount, "spent": total_spent,
                        "remaining": q(overall.amount - total_spent), "percent": p,
                        "status": status_for(p, warn_at), "previous_spent": prev_total}
    budgeted = {i["category"] for i in items}
    unbudgeted = [{"category": cid, "category_name": cats[cid].name if cid in cats else "Uncategorised",
                   "category_color": cats[cid].color if cid in cats else "#94A3B8", "spent": s}
                  for cid, s in spent.items() if cid not in budgeted]
    return {"month": month, "warning_percent": warn_at, "overall": overall_item, "categories": items,
            "unbudgeted": sorted(unbudgeted, key=lambda x: -x["spent"]), "total_spent": total_spent,
            "previous_total_spent": prev_total}


def _round_up(value):
    value = float(value)
    step = 100 if value >= 1000 else 10 if value >= 100 else 5
    return Decimal(int(math.ceil(value / step) * step))


def recommendations(user, month, lookback=3):
    """Suggested budgets: average of the last `lookback` complete months with a 5% efficiency target."""
    month = month_start(month)
    start = add_months(month, -lookback)
    end = month_end(add_months(month, -1))
    rows = (Transaction.objects.filter(user=user, type="expense", date__gte=start, date__lte=end)
            .values("category_id", "category__name").annotate(s=Sum("amount")))
    months_with_data = (Transaction.objects.filter(user=user, type="expense", date__gte=start, date__lte=end)
                        .dates("date", "month").count())
    if not months_with_data:
        return {"month": month, "basis_months": 0, "items": [], "overall": None}
    existing = {b.category_id: b.amount for b in Budget.objects.filter(user=user, month=month)}
    items, total_avg = [], Decimal("0")
    for r in sorted(rows, key=lambda r: -r["s"]):
        avg = Decimal(r["s"]) / months_with_data
        total_avg += avg
        suggested = _round_up(avg * Decimal("0.95"))
        items.append({"category": r["category_id"], "category_name": r["category__name"],
                      "average_monthly": q(avg), "suggested": suggested, "current_budget": existing.get(r["category_id"]),
                      "reason": f"Average of {months_with_data} recent month(s), trimmed by 5%."})
    overall = {"average_monthly": q(total_avg), "suggested": _round_up(total_avg * Decimal("0.95")),
               "current_budget": existing.get(None)}
    return {"month": month, "basis_months": months_with_data, "items": items, "overall": overall}
