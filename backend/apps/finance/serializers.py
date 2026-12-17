import os
from drf_spectacular.utils import extend_schema_field
from datetime import date

from django.conf import settings
from rest_framework import serializers

from apps.core.fields import UserOwnedField

from .models import Account, Category, RecurringTransaction, Transaction

ALLOWED_RECEIPT_EXT = {"pdf", "jpg", "jpeg", "png", "webp"}
HEX = serializers.RegexField(r"^#[0-9A-Fa-f]{6}$", error_messages={"invalid": "Use a hex colour like #FFB627."})


class CategorySerializer(serializers.ModelSerializer):
    color = serializers.RegexField(r"^#[0-9A-Fa-f]{6}$", required=False,
                                   error_messages={"invalid": "Use a hex colour like #FFB627."})
    transaction_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Category
        fields = ["id", "name", "type", "icon", "color", "is_default", "transaction_count"]
        read_only_fields = ["is_default"]
        validators = []

    def validate_name(self, value):
        return value.strip()

    def validate(self, attrs):
        user = self.context["request"].user
        name = attrs.get("name", getattr(self.instance, "name", None))
        ctype = attrs.get("type", getattr(self.instance, "type", None))
        if self.instance and "type" in attrs and attrs["type"] != self.instance.type and self.instance.transactions.exists():
            raise serializers.ValidationError({"type": "Cannot change the type of a category that has transactions."})
        dup = Category.objects.filter(user=user, name__iexact=name, type=ctype)
        if self.instance:
            dup = dup.exclude(pk=self.instance.pk)
        if dup.exists():
            raise serializers.ValidationError({"name": "You already have a category with this name."})
        return attrs


class AccountSerializer(serializers.ModelSerializer):
    balance = serializers.SerializerMethodField()

    class Meta:
        model = Account
        fields = ["id", "name", "type", "opening_balance", "color", "is_archived", "balance", "created_at"]
        read_only_fields = ["created_at"]
        validators = []

    def get_balance(self, obj):
        balances = self.context.get("balances")
        if balances is None:
            from .services import account_balances
            balances = account_balances(obj.user)
        return str(balances.get(obj.id, obj.opening_balance))

    def validate_name(self, value):
        value = value.strip()
        user = self.context["request"].user
        dup = Account.objects.filter(user=user, name__iexact=value)
        if self.instance:
            dup = dup.exclude(pk=self.instance.pk)
        if dup.exists():
            raise serializers.ValidationError("You already have an account with this name.")
        return value


class TransactionSerializer(serializers.ModelSerializer):
    account = UserOwnedField(queryset=Account.objects.all())
    to_account = UserOwnedField(queryset=Account.objects.all(), required=False, allow_null=True)
    category = UserOwnedField(queryset=Category.objects.all(), required=False, allow_null=True)
    account_name = serializers.CharField(source="account.name", read_only=True)
    to_account_name = serializers.CharField(source="to_account.name", read_only=True, default=None)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    category_color = serializers.CharField(source="category.color", read_only=True, default=None)
    category_icon = serializers.CharField(source="category.icon", read_only=True, default=None)
    has_receipt = serializers.SerializerMethodField()
    receipt = serializers.FileField(write_only=True, required=False, allow_null=True)
    remove_receipt = serializers.BooleanField(write_only=True, required=False, default=False)

    class Meta:
        model = Transaction
        fields = ["id", "type", "amount", "account", "account_name", "to_account", "to_account_name", "category",
                  "category_name", "category_color", "category_icon", "date", "description", "payment_method", "notes",
                  "has_receipt", "receipt", "remove_receipt", "recurring", "created_at"]
        read_only_fields = ["recurring", "created_at"]

    @extend_schema_field(bool)
    def get_has_receipt(self, obj):
        return bool(obj.receipt)

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value

    def validate_date(self, value):
        if value.year < 1990 or value.year > 2100:
            raise serializers.ValidationError("Date is out of the supported range.")
        return value

    def validate_receipt(self, value):
        if value is None:
            return value
        ext = os.path.splitext(value.name)[1].lstrip(".").lower()
        if ext not in ALLOWED_RECEIPT_EXT:
            raise serializers.ValidationError("Receipts must be PDF, JPG, PNG or WEBP.")
        if value.size > settings.MAX_RECEIPT_BYTES:
            raise serializers.ValidationError("Receipt must be 5 MB or smaller.")
        head = value.read(12)
        value.seek(0)
        ok = (head.startswith(b"%PDF") or head.startswith(b"\xff\xd8\xff") or head.startswith(b"\x89PNG")
              or (head[:4] == b"RIFF" and head[8:12] == b"WEBP"))
        if not ok:
            raise serializers.ValidationError("File content does not match an allowed receipt type.")
        return value

    def validate(self, attrs):
        inst = self.instance
        get = lambda k: attrs[k] if k in attrs else getattr(inst, k, None)
        ttype, account, to_account, category = get("type"), get("account"), get("to_account"), get("category")
        if ttype == "transfer":
            if not to_account:
                raise serializers.ValidationError({"to_account": "Transfers need a destination account."})
            if to_account == account:
                raise serializers.ValidationError({"to_account": "Source and destination accounts must differ."})
            attrs["category"] = None
        else:
            if to_account:
                raise serializers.ValidationError({"to_account": "Only transfers can have a destination account."})
            if not category:
                raise serializers.ValidationError({"category": "Category is required."})
            if category.type != ttype:
                raise serializers.ValidationError({"category": f"Choose an {ttype} category."})
        if account and account.is_archived and (inst is None or inst.account_id != account.id):
            raise serializers.ValidationError({"account": "This account is archived."})
        return attrs

    def create(self, validated):
        validated.pop("remove_receipt", None)
        validated["user"] = self.context["request"].user
        return super().create(validated)

    def update(self, instance, validated):
        new_receipt = validated.get("receipt")
        remove = validated.pop("remove_receipt", False)
        if (remove or new_receipt) and instance.receipt:
            instance.receipt.delete(save=False)
            instance.receipt = ""
        if not new_receipt:
            validated.pop("receipt", None)
        if "to_account" not in validated and validated.get("type", instance.type) != "transfer":
            validated["to_account"] = None
        return super().update(instance, validated)


class RecurringSerializer(serializers.ModelSerializer):
    account = UserOwnedField(queryset=Account.objects.all())
    category = UserOwnedField(queryset=Category.objects.all())
    account_name = serializers.CharField(source="account.name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_color = serializers.CharField(source="category.color", read_only=True)
    monthly_equivalent = serializers.SerializerMethodField()

    class Meta:
        model = RecurringTransaction
        fields = ["id", "type", "amount", "account", "account_name", "category", "category_name", "category_color",
                  "description", "frequency", "start_date", "end_date", "next_run_date", "last_generated", "is_active",
                  "is_subscription", "monthly_equivalent", "created_at"]
        read_only_fields = ["next_run_date", "last_generated", "is_active", "created_at"]

    @extend_schema_field(str)
    def get_monthly_equivalent(self, obj):
        from .services import monthly_equivalent
        return str(monthly_equivalent(obj.amount, obj.frequency))

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value

    def validate(self, attrs):
        get = lambda k: attrs[k] if k in attrs else getattr(self.instance, k, None)
        if get("end_date") and get("end_date") < get("start_date"):
            raise serializers.ValidationError({"end_date": "End date must be on or after the start date."})
        if get("category").type != get("type"):
            raise serializers.ValidationError({"category": f"Choose an {get('type')} category."})
        if get("type") != "expense" and attrs.get("is_subscription"):
            raise serializers.ValidationError({"is_subscription": "Only expenses can be subscriptions."})
        return attrs
