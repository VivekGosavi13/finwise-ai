from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import GoalContribution, SavingsGoal
from .serializers import ContributionSerializer, SavingsGoalSerializer
from .services import goal_progress


class GoalViewSet(viewsets.ModelViewSet):
    serializer_class = SavingsGoalSerializer
    pagination_class = None
    filterset_fields = ["is_archived"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return SavingsGoal.objects.none()
        return SavingsGoal.objects.filter(user=self.request.user).prefetch_related("contributions")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["get", "post"], url_path="contributions")
    def contributions(self, request, pk=None):
        goal = self.get_object()
        if request.method == "GET":
            return Response(ContributionSerializer(goal.contributions.all(), many=True).data)
        ser = ContributionSerializer(data=request.data, context={"goal": goal, "request": request})
        ser.is_valid(raise_exception=True)
        ser.save(goal=goal)
        return Response({"contribution": ser.data, "goal": SavingsGoalSerializer(goal, context={"request": request}).data},
                        status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete"], url_path=r"contributions/(?P<contribution_id>[0-9]+)")
    def delete_contribution(self, request, pk=None, contribution_id=None):
        goal = self.get_object()
        c = get_object_or_404(GoalContribution, pk=contribution_id, goal=goal)
        # Removing a deposit must not push the saved amount below zero.
        if c.kind == "deposit":
            from .services import current_amount
            if current_amount(goal) - c.amount < 0:
                return Response({"error": {"code": "invalid", "details": {},
                                           "message": "Remove later withdrawals first; saved amount cannot go below zero."}},
                                status=status.HTTP_400_BAD_REQUEST)
        c.delete()
        goal = SavingsGoal.objects.get(pk=goal.pk)
        return Response(SavingsGoalSerializer(goal, context={"request": request}).data)
