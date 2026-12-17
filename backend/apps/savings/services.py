import math
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Sum

from apps.core.utils import add_months, pct, q

from .models import GoalContribution


def current_amount(goal):
    agg = goal.contributions.values("kind").annotate(s=Sum("amount"))
    total = Decimal("0")
    for r in agg:
        total += r["s"] if r["kind"] == "deposit" else -r["s"]
    return q(total)


def goal_progress(goal, today=None, current=None):
    today = today or date.today()
    cur = current if current is not None else current_amount(goal)
    remaining = max(q(goal.target_amount - cur), q(0))
    window_start = today - timedelta(days=90)
    net_recent = Decimal("0")
    for c in goal.contributions.filter(date__gte=window_start, date__lte=today):
        net_recent += c.amount if c.kind == "deposit" else -c.amount
    first = goal.contributions.order_by("date").values_list("date", flat=True).first()
    span_days = max(1, min(90, (today - first).days + 1)) if first else 90
    monthly_rate = q(net_recent / Decimal(span_days) * Decimal("30.4375")) if first else q(0)
    est = None
    if remaining == 0:
        est = today
    elif monthly_rate > 0:
        months = math.ceil(float(remaining / monthly_rate))
        est = add_months(today, months)
    required = None
    if goal.target_date and remaining > 0 and goal.target_date > today:
        months_left = max(1, (goal.target_date.year - today.year) * 12 + goal.target_date.month - today.month)
        required = q(remaining / months_left)
    on_track = None
    if goal.target_date and remaining > 0 and est:
        on_track = est <= goal.target_date
    return {"current_amount": cur, "remaining_amount": remaining, "percent": min(pct(cur, goal.target_amount) or 0, 100.0),
            "is_completed": cur >= goal.target_amount, "monthly_rate": monthly_rate, "estimated_completion": est,
            "required_monthly": required, "on_track": on_track}
