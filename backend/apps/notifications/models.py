from django.conf import settings
from django.db import models


class Notification(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=30)
    severity = models.CharField(max_length=10, default="info")
    title = models.CharField(max_length=120)
    message = models.CharField(max_length=300)
    link = models.CharField(max_length=60, blank=True)
    key = models.CharField(max_length=120, help_text="Deduplication key")
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["user", "key"], name="uniq_notification_key")]
        indexes = [models.Index(fields=["user", "is_read"], name="notif_user_read")]
