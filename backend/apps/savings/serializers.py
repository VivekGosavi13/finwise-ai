from rest_framework import serializers

from .models import GoalContribution, SavingsGoal
from .services import current_amount, goal_progress


class SavingsGoalSerializer(serializers.ModelSerializer):
    color = serializers.RegexField(r"^#[0-9A-Fa-f]{6}$", required=False)
    progress = serializers.SerializerMethodField()

    class Meta:
        model = SavingsGoal
        fields = ["id", "name", "description", "target_amount", "target_date", "icon", "color", "is_archived",
                  "progress", "created_at"]
        read_only_fields = ["created_at"]

    def get_progress(self, obj):
        return goal_progress(obj)

    def validate_target_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Target must be greater than zero.")
        return value


class ContributionSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoalContribution
        fields = ["id", "kind", "amount", "date", "note", "created_at"]
        read_only_fields = ["created_at"]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value

    def validate(self, attrs):
        goal = self.context["goal"]
        if attrs.get("kind") == "withdrawal" and attrs["amount"] > current_amount(goal):
            raise serializers.ValidationError({"amount": "Cannot withdraw more than the amount saved."})
        return attrs
