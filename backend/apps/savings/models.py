from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q


class SavingsGoal(models.Model):
    """A goal is an earmark/allocation of savings. Contributions do NOT create expense transactions
    and do not change account balances, so money is never counted as spent twice."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="goals")
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    target_amount = models.DecimalField(max_digits=14, decimal_places=2)
    target_date = models.DateField(null=True, blank=True)
    icon = models.CharField(max_length=30, default="target")
    color = models.CharField(max_length=7, default="#FFB627")
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["is_archived", "target_date", "name"]
        constraints = [models.CheckConstraint(condition=Q(target_amount__gt=0), name="goal_target_positive")]

    def __str__(self):
        return self.name


class GoalContribution(models.Model):
    DEPOSIT, WITHDRAWAL = "deposit", "withdrawal"
    goal = models.ForeignKey(SavingsGoal, on_delete=models.CASCADE, related_name="contributions")
    kind = models.CharField(max_length=10, choices=[(DEPOSIT, "Deposit"), (WITHDRAWAL, "Withdrawal")], default=DEPOSIT)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    date = models.DateField()
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="contribution_amount_positive")]
        indexes = [models.Index(fields=["goal", "date"], name="contrib_goal_date")]
