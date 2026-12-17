from django.conf import settings
from django.db import models


class FinancialInsight(models.Model):
    """Stored monthly AI/rule-based summaries."""
    MONTHLY = "monthly_summary"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="insights")
    kind = models.CharField(max_length=30, default=MONTHLY)
    period = models.DateField()
    data = models.JSONField(default=dict)
    narrative = models.TextField(blank=True)
    mode = models.CharField(max_length=20, default="fallback")  # "ai" or "fallback"
    provider = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-period"]
        constraints = [models.UniqueConstraint(fields=["user", "kind", "period"], name="uniq_insight_period")]
