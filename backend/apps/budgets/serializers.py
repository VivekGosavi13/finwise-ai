from rest_framework import serializers

from apps.core.fields import UserOwnedField
from apps.core.utils import month_start
from apps.finance.models import Category

from .models import Budget


class BudgetSerializer(serializers.ModelSerializer):
    category = UserOwnedField(queryset=Category.objects.all(), required=False, allow_null=True)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = Budget
        fields = ["id", "month", "category", "category_name", "amount"]
        validators = []

    def validate_month(self, value):
        return month_start(value)

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Budget must be greater than zero.")
        return value

    def validate(self, attrs):
        cat = attrs.get("category", getattr(self.instance, "category", None))
        if cat and cat.type != "expense":
            raise serializers.ValidationError({"category": "Budgets apply to expense categories only."})
        month = attrs.get("month", getattr(self.instance, "month", None))
        dup = Budget.objects.filter(user=self.context["request"].user, month=month, category=cat)
        if self.instance:
            dup = dup.exclude(pk=self.instance.pk)
        if dup.exists():
            raise serializers.ValidationError("A budget for this month and category already exists.")
        return attrs
