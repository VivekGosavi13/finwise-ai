from datetime import date

from apps.core.utils import month_start
from apps.finance.models import Account
from apps.finance.services import account_balances, upcoming_occurrences

from .models import Notification


def _add(user, key, **fields):
    Notification.objects.get_or_create(user=user, key=key, defaults=fields)


def refresh_notifications(user, today=None):
    """Create (idempotently) budget, bill, low-balance and goal notifications from live data."""
    from apps.budgets.services import budget_status
    from apps.savings.models import SavingsGoal
    from apps.savings.services import goal_progress
    today = today or date.today()
    ym = f"{today:%Y-%m}"
    bs = budget_status(user, month_start(today))
    rows = ([{**bs["overall"], "category_name": "Overall", "category": 0}] if bs["overall"] else []) + bs["categories"]
    for b in rows:
        if b["status"] == "exceeded":
            _add(user, f"budget:{ym}:{b['category']}:exceeded", kind="budget_exceeded", severity="danger",
                 title=f"{b['category_name']} budget exceeded", message=f"You have used {b['percent']}% of this month's budget.",
                 link="/budgets")
        elif b["status"] == "warning":
            _add(user, f"budget:{ym}:{b['category']}:warning", kind="budget_warning", severity="warning",
                 title=f"Approaching {b['category_name']} budget", message=f"{b['percent']}% of the budget is used.", link="/budgets")
    for u in upcoming_occurrences(user, 3, today):
        if u["type"] == "expense":
            _add(user, f"bill:{u['recurring_id']}:{u['date']}", kind="bill_due", severity="info",
                 title=f"Upcoming payment: {u['description']}", message=f"{u['amount']} due on {u['date']:%d %b}.", link="/recurring")
    threshold = user.profile.low_balance_threshold
    if threshold is not None:
        bal = account_balances(user)
        for a in Account.objects.filter(user=user, is_archived=False).exclude(type="credit_card"):
            if bal[a.id] < threshold:
                _add(user, f"lowbalance:{a.id}:{today:%Y-%m-%d}", kind="low_balance", severity="warning",
                     title=f"Low balance: {a.name}", message=f"Balance is {bal[a.id]}, below your alert level of {threshold}.",
                     link="/accounts")
    for g in SavingsGoal.objects.filter(user=user, is_archived=False):
        if goal_progress(g, today)["is_completed"]:
            _add(user, f"goal:{g.id}:done", kind="goal_completed", severity="success", title=f"Goal reached: {g.name}",
                 message="Congratulations, you reached your target!", link="/goals")
