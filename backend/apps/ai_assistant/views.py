import json
from datetime import date

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter

from apps.analytics import services as an
from apps.core.throttling import AIThrottle
from apps.core.utils import month_start, parse_month

from . import chat, providers
from .models import FinancialInsight
from .serializers import ChatSerializer


@extend_schema(responses=OpenApiTypes.OBJECT)
class StatusView(APIView):
    def get(self, request):
        return Response(providers.provider_status())


@extend_schema(request=ChatSerializer, responses=OpenApiTypes.OBJECT)
class ChatView(APIView):
    throttle_classes = [AIThrottle]

    def post(self, request):
        ser = ChatSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return Response(chat.answer_question(request.user, ser.validated_data["message"]))


@extend_schema(responses=OpenApiTypes.OBJECT)
class InsightsView(APIView):
    def get(self, request):
        return Response({"source": "rules", "items": an.insights(request.user)})


@extend_schema(request={"application/json": {"type": "object", "properties": {"month": {"type": "string", "example": "2026-12"}}}}, responses=OpenApiTypes.OBJECT)
class MonthlySummaryView(APIView):
    throttle_classes = [AIThrottle]

    def _month(self, request):
        raw = request.data.get("month") or request.query_params.get("month")
        try:
            return parse_month(raw, default=month_start(date.today()))
        except ValueError as exc:
            raise ValidationError({"month": str(exc)})

    def _payload(self, ins):
        return {"month": ins.period, "narrative": ins.narrative, "mode": ins.mode, "provider": ins.provider,
                "generated_at": ins.created_at, "data": ins.data}

    def get(self, request):
        month = self._month(request)
        ins = FinancialInsight.objects.filter(user=request.user, kind="monthly_summary", period=month).first()
        return Response(self._payload(ins) if ins else None)

    def post(self, request):
        month = self._month(request)
        data, narrative, mode, prov = chat.build_monthly_summary(request.user, month)
        ins, _ = FinancialInsight.objects.update_or_create(
            user=request.user, kind="monthly_summary", period=month,
            defaults={"data": json.loads(json.dumps(data, default=chat._jsonable)), "narrative": narrative, "mode": mode, "provider": prov})
        return Response(self._payload(ins))
