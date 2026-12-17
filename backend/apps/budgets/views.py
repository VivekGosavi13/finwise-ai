from datetime import date

from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.utils import add_months, month_start, parse_month
from apps.finance.models import Category

from . import services
from .models import Budget
from .serializers import BudgetSerializer


def _month_param(request):
    try:
        return parse_month(request.query_params.get("month"), default=month_start(date.today()))
    except ValueError as exc:
        from rest_framework.exceptions import ValidationError
        raise ValidationError({"month": str(exc)})


class BudgetViewSet(viewsets.ModelViewSet):
    serializer_class = BudgetSerializer
    pagination_class = None
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Budget.objects.none()
        qs = Budget.objects.filter(user=self.request.user).select_related("category")
        if self.request.query_params.get("month"):
            qs = qs.filter(month=_month_param(self.request))
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=False, methods=["get"])
    def status(self, request):
        return Response(services.budget_status(request.user, _month_param(request)))

    @action(detail=False, methods=["get"])
    def recommendations(self, request):
        return Response(services.recommendations(request.user, _month_param(request)))

    @action(detail=False, methods=["post"])
    def bulk(self, request):
        """Upsert several budgets at once: {"month": "YYYY-MM", "items": [{"category": id|null, "amount": n}]}"""
        try:
            month = parse_month(request.data.get("month"), default=month_start(date.today()))
        except ValueError as exc:
            return Response({"error": {"code": "invalid", "message": str(exc), "details": {}}}, status=400)
        items = request.data.get("items") or []
        if not isinstance(items, list) or not items:
            return Response({"error": {"code": "invalid", "message": "items must be a non-empty list.", "details": {}}}, status=400)
        saved = []
        with transaction.atomic():
            for item in items:
                ser = BudgetSerializer(data={"month": month, "category": item.get("category"), "amount": item.get("amount")},
                                       context={"request": request})
                # upsert: reuse existing row if present
                existing = Budget.objects.filter(user=request.user, month=month, category_id=item.get("category")).first()
                if existing:
                    ser = BudgetSerializer(existing, data={"amount": item.get("amount")}, partial=True, context={"request": request})
                ser.is_valid(raise_exception=True)
                saved.append(ser.save(user=request.user) if not existing else ser.save())
        return Response(BudgetSerializer(saved, many=True).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="copy-previous")
    def copy_previous(self, request):
        month = parse_month(request.data.get("month"), default=month_start(date.today()))
        prev = add_months(month, -1)
        created = 0
        for b in Budget.objects.filter(user=request.user, month=prev):
            _, was = Budget.objects.get_or_create(user=request.user, month=month, category=b.category,
                                                  defaults={"amount": b.amount})
            created += int(was)
        return Response({"created": created})
