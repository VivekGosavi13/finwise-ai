from django.conf import settings
from django.db import models
from django.db.models import Q


class Budget(models.Model):
    """Monthly spending limit. category=NULL means the overall monthly limit."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="budgets")
    month = models.DateField(help_text="First day of the month")
    category = models.ForeignKey("finance.Category", null=True, blank=True, on_delete=models.CASCADE,
                                 related_name="budgets")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["month", "category__name"]
        indexes = [models.Index(fields=["user", "month"], name="budget_user_month")]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="budget_amount_positive"),
            models.UniqueConstraint(fields=["user", "month", "category"], condition=Q(category__isnull=False),
                                    name="uniq_budget_category_month"),
            models.UniqueConstraint(fields=["user", "month"], condition=Q(category__isnull=True),
                                    name="uniq_budget_overall_month"),
        ]

    def __str__(self):
        return f"{self.month:%Y-%m} {self.category or 'Overall'}: {self.amount}"
