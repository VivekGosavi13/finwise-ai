import hashlib
import re
import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import F, Q

MONEY = dict(max_digits=14, decimal_places=2)


def normalize_description(text):
    text = re.sub(r"[0-9#*_\-/.,:;()]+", " ", (text or "").lower())
    return re.sub(r"\s+", " ", text).strip()


class Category(models.Model):
    INCOME, EXPENSE = "income", "expense"
    TYPES = [(INCOME, "Income"), (EXPENSE, "Expense")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="categories")
    name = models.CharField(max_length=60)
    type = models.CharField(max_length=10, choices=TYPES)
    icon = models.CharField(max_length=30, default="tag")
    color = models.CharField(max_length=7, default="#FFB627")
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["type", "name"]
        constraints = [models.UniqueConstraint(fields=["user", "type", "name"], name="uniq_category_per_user_type")]

    def __str__(self):
        return f"{self.name} ({self.type})"


class Account(models.Model):
    TYPES = [("cash", "Cash"), ("savings", "Savings account"), ("current", "Current account"),
             ("wallet", "Digital wallet"), ("credit_card", "Credit card"), ("investment", "Investment")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="accounts")
    name = models.CharField(max_length=80)
    type = models.CharField(max_length=20, choices=TYPES, default="cash")
    opening_balance = models.DecimalField(default=Decimal("0.00"), **MONEY)
    color = models.CharField(max_length=7, default="#FFB627")
    is_archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["is_archived", "name"]
        constraints = [models.UniqueConstraint(fields=["user", "name"], name="uniq_account_name_per_user")]

    def __str__(self):
        return self.name


def receipt_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"receipts/{instance.user_id}/{uuid.uuid4().hex}.{ext}"


class RecurringTransaction(models.Model):
    FREQ = [("daily", "Daily"), ("weekly", "Weekly"), ("monthly", "Monthly"), ("yearly", "Yearly")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recurring")
    type = models.CharField(max_length=10, choices=Category.TYPES)
    amount = models.DecimalField(**MONEY)
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="recurring")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="recurring")
    description = models.CharField(max_length=200)
    frequency = models.CharField(max_length=10, choices=FREQ, default="monthly")
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    next_run_date = models.DateField(null=True, blank=True, db_index=True)
    run_count = models.PositiveIntegerField(default=0)
    last_generated = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_subscription = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_active", "next_run_date", "description"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="recurring_amount_positive"),
            models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")),
                                   name="recurring_end_after_start"),
        ]

    def __str__(self):
        return f"{self.description} ({self.frequency})"


class Transaction(models.Model):
    INCOME, EXPENSE, TRANSFER = "income", "expense", "transfer"
    TYPES = [(INCOME, "Income"), (EXPENSE, "Expense"), (TRANSFER, "Transfer")]
    METHODS = [("cash", "Cash"), ("card", "Card"), ("bank_transfer", "Bank transfer"), ("upi", "UPI / Wallet"),
               ("cheque", "Cheque"), ("other", "Other")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="transactions")
    type = models.CharField(max_length=10, choices=TYPES)
    amount = models.DecimalField(**MONEY)
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="transactions")
    to_account = models.ForeignKey(Account, null=True, blank=True, on_delete=models.PROTECT,
                                   related_name="incoming_transfers")
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.PROTECT, related_name="transactions")
    date = models.DateField()
    description = models.CharField(max_length=200, blank=True)
    payment_method = models.CharField(max_length=20, choices=METHODS, default="other")
    notes = models.TextField(blank=True)
    receipt = models.FileField(upload_to=receipt_path, blank=True)
    recurring = models.ForeignKey(RecurringTransaction, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="generated")
    fingerprint = models.CharField(max_length=40, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-id"]
        indexes = [
            models.Index(fields=["user", "date"], name="txn_user_date"),
            models.Index(fields=["user", "type", "date"], name="txn_user_type_date"),
            models.Index(fields=["user", "category", "date"], name="txn_user_cat_date"),
            models.Index(fields=["user", "account"], name="txn_user_account"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="txn_amount_positive"),
            models.CheckConstraint(
                condition=(Q(type="transfer", to_account__isnull=False) & ~Q(to_account=F("account")))
                | (~Q(type="transfer") & Q(to_account__isnull=True)),
                name="txn_transfer_shape"),
            models.UniqueConstraint(fields=["recurring", "date"], condition=Q(recurring__isnull=False),
                                    name="uniq_recurring_occurrence"),
        ]

    def compute_fingerprint(self):
        raw = f"{self.account_id}|{self.date}|{self.amount}|{self.type}|{normalize_description(self.description)}"
        return hashlib.sha1(raw.encode()).hexdigest()

    def save(self, *args, **kwargs):
        self.fingerprint = self.compute_fingerprint()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.type} {self.amount} on {self.date}"
