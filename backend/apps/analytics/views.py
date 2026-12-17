from datetime import date

from django.http import HttpResponse
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter

from apps.core.throttling import HeavyThrottle
from apps.core.utils import add_months, month_end, month_start, parse_month, resolve_range
from apps.core.utils import q
from apps.finance.models import Account, Transaction
from apps.finance.services import account_balances, total_balance, upcoming_occurrences

from . import exports, services


def _parse_date(value, name):
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        raise ValidationError({name: "Use YYYY-MM-DD."})


def _range(request):
    p = request.query_params
    try:
        return resolve_range(p.get("period", "month"), date.today(), _parse_date(p.get("anchor"), "anchor"),
                             _parse_date(p.get("start"), "start"), _parse_date(p.get("end"), "end"))
    except ValueError as exc:
        raise ValidationError({"period": str(exc)})


def _month(request, key="month"):
    try:
        return parse_month(request.query_params.get(key), default=month_start(date.today()))
    except ValueError as exc:
        raise ValidationError({key: str(exc)})


@extend_schema(responses=OpenApiTypes.OBJECT)
class DashboardSummaryView(APIView):
    def get(self, request):
        from apps.budgets.services import budget_status
        from apps.finance.services import generate_due_transactions
        from apps.notifications.services import refresh_notifications
        from apps.savings.models import SavingsGoal
        from apps.savings.serializers import SavingsGoalSerializer
        generate_due_transactions(request.user)  # keep recurring schedules current
        start, end = _range(request)
        user = request.user
        t = services.totals(user, start, end)
        gran, flow = services.cashflow(user, start, end)
        recent = Transaction.objects.filter(user=user).select_related("category", "account").order_by("-date", "-id")[:8]
        from apps.finance.serializers import TransactionSerializer
        balances = account_balances(user)
        accounts = [{"id": a.id, "name": a.name, "type": a.type, "color": a.color, "balance": balances[a.id]}
                    for a in Account.objects.filter(user=user, is_archived=False)]
        bs = budget_status(user, month_start(date.today()))
        goals = SavingsGoal.objects.filter(user=user, is_archived=False)[:4]
        refresh_notifications(user)
        return Response({
            "range": {"start": start, "end": end, "granularity": gran},
            "total_balance": total_balance(user), **t,
            "cashflow": flow,
            "category_breakdown": services.category_breakdown(user, start, end)[:10],
            "recent_transactions": TransactionSerializer(recent, many=True, context={"request": request}).data,
            "budget": {"month": bs["month"], "overall": bs["overall"], "categories": bs["categories"][:6]},
            "goals": SavingsGoalSerializer(goals, many=True, context={"request": request}).data,
            "accounts": accounts, "health": services.health_score(user),
            "upcoming": upcoming_occurrences(user, 14)[:6], "has_data": Transaction.objects.filter(user=user).exists(),
        })


@extend_schema(responses=OpenApiTypes.OBJECT)
class DashboardAnalyticsView(APIView):
    def get(self, request):
        user = request.user
        start, end = _range(request)
        span = (end - start).days + 1
        from datetime import timedelta
        prev_end = start - timedelta(days=1)
        prev_start = prev_end - timedelta(days=span - 1)
        cur_cats = services.category_breakdown(user, start, end)
        prev = {c["category"]: c for c in services.category_breakdown(user, prev_start, prev_end)}
        for c in cur_cats:
            p = prev.get(c["category"])
            c["previous_total"] = p["total"] if p else q(0)
        return Response({
            "range": {"start": start, "end": end, "previous_start": prev_start, "previous_end": prev_end},
            "monthly_trend": services.monthly_series(user, 12),
            "net_worth_trend": services.net_worth_trend(user, 12),
            "categories": cur_cats, "totals": services.totals(user, start, end),
            "previous_totals": services.totals(user, prev_start, prev_end),
            "emergency_fund": services.emergency_fund(user),
        })


@extend_schema(responses=OpenApiTypes.OBJECT)
class HealthScoreView(APIView):
    def get(self, request):
        return Response(services.health_score(request.user))


@extend_schema(responses=OpenApiTypes.OBJECT)
class EmergencyFundView(APIView):
    def get(self, request):
        try:
            months = max(1, min(int(request.query_params.get("months", 6)), 24))
        except ValueError:
            raise ValidationError({"months": "Must be an integer."})
        return Response(services.emergency_fund(request.user, target_months=months))


@extend_schema(responses=OpenApiTypes.OBJECT)
class SubscriptionsView(APIView):
    def get(self, request):
        return Response(services.subscription_summary(request.user))


@extend_schema(responses=OpenApiTypes.OBJECT)
class AnomaliesView(APIView):
    def get(self, request):
        return Response(services.detect_anomalies(request.user))


@extend_schema(responses=OpenApiTypes.OBJECT)
class CalendarView(APIView):
    def get(self, request):
        return Response(services.calendar_data(request.user, _month(request)))


def _report_data(user, start, end, granularity):
    t = services.totals(user, start, end)
    _, flow = services.cashflow(user, start, end, granularity)
    cats = services.category_breakdown(user, start, end)
    accts = []
    for a in Account.objects.filter(user=user):
        agg = Transaction.objects.filter(user=user, date__gte=start, date__lte=end)
        inc = sum((x.amount for x in agg.filter(account=a, type="income")), q(0))
        exp = sum((x.amount for x in agg.filter(account=a, type="expense")), q(0))
        if inc or exp or not a.is_archived:
            accts.append({"id": a.id, "name": a.name, "income": inc, "expense": exp,
                          "closing_balance": account_balances(user, end)[a.id]})
    return {"totals": t, "periods": flow, "categories": cats, "accounts": accts}


@extend_schema(responses=OpenApiTypes.OBJECT)
class MonthlyReportView(APIView):
    def get(self, request):
        from apps.budgets.services import budget_status
        month = _month(request)
        user = request.user
        data = _report_data(user, month, month_end(month), "day")
        prev = add_months(month, -1)
        data.update({"month": month, "previous_totals": services.totals(user, prev, month_end(prev)),
                     "category_change": services.category_change(user, month),
                     "budget": budget_status(user, month),
                     "top_transactions": [
                         {"id": t.id, "date": t.date, "description": t.description, "amount": t.amount,
                          "category": t.category.name if t.category else None}
                         for t in Transaction.objects.filter(user=user, type="expense", date__gte=month, date__lte=month_end(month))
                         .select_related("category").order_by("-amount")[:5]]})
        return Response(data)


@extend_schema(responses=OpenApiTypes.OBJECT)
class YearlyReportView(APIView):
    def get(self, request):
        try:
            year = int(request.query_params.get("year", date.today().year))
            if not 1990 <= year <= 2100:
                raise ValueError
        except ValueError:
            raise ValidationError({"year": "Enter a valid year."})
        data = _report_data(request.user, date(year, 1, 1), date(year, 12, 31), "month")
        data.update({"year": year, "previous_totals": services.totals(request.user, date(year - 1, 1, 1), date(year - 1, 12, 31))})
        return Response(data)


@extend_schema(parameters=[OpenApiParameter('file_format', str, enum=['csv','pdf']), OpenApiParameter('scope', str, enum=['transactions','monthly','yearly'])], responses=OpenApiTypes.BINARY)
class ExportView(APIView):
    """GET /api/reports/export/?format=csv|pdf&scope=transactions|monthly|yearly&month=YYYY-MM&year=YYYY"""
    throttle_classes = [HeavyThrottle]

    def get(self, request):
        fmt = request.query_params.get("file_format", request.query_params.get("format", "csv")).lower()
        scope = request.query_params.get("scope", "transactions")
        user, currency = request.user, request.user.profile.currency
        if fmt not in ("csv", "pdf") or scope not in ("transactions", "monthly", "yearly"):
            raise ValidationError({"detail": "format must be csv|pdf and scope transactions|monthly|yearly."})
        if scope == "transactions":
            start, end = _range(request) if request.query_params.get("period") else (date(1990, 1, 1), date(2100, 12, 31))
            qs = Transaction.objects.filter(user=user, date__gte=start, date__lte=end).order_by("date", "id")
            if fmt == "pdf":
                raise ValidationError({"detail": "Transaction exports are CSV only; use monthly or yearly scope for PDF."})
            resp = HttpResponse(exports.transactions_csv(qs), content_type="text/csv; charset=utf-8")
            resp["Content-Disposition"] = 'attachment; filename="finwise-transactions.csv"'
            return resp
        if scope == "monthly":
            month = _month(request)
            start, end, gran, label = month, month_end(month), "day", month.strftime("%B %Y")
        else:
            year = int(request.query_params.get("year", date.today().year))
            start, end, gran, label = date(year, 1, 1), date(year, 12, 31), "month", str(year)
        d = _report_data(user, start, end, gran)
        t = d["totals"]
        if fmt == "csv":
            import csv, io
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["period", "income", "expense", "net"])
            for p in d["periods"]:
                w.writerow([p["label"], p["income"], p["expense"], p["net"]])
            w.writerow([])
            w.writerow(["category", "amount", "percent"])
            for c in d["categories"]:
                w.writerow([exports._safe(c["name"]), c["total"], c["percent"]])
            resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="finwise-{scope}-report.csv"'
            return resp
        summary = [("Total income", t["income"]), ("Total expenses", t["expense"]), ("Net savings", t["savings"]),
                   ("Savings rate", f"{t['savings_rate']}%" if t["savings_rate"] is not None else "n/a"),
                   ("Transactions", t["transaction_count"])]
        cats = [[c["name"], str(c["total"]), f"{c['percent']}%"] for c in d["categories"]]
        periods = [[p["label"], str(p["income"]), str(p["expense"]), str(p["net"])] for p in d["periods"]
                   if p["income"] or p["expense"]]
        pdf = exports.report_pdf(f"FinWise AI - {scope.title()} report", label, currency, summary, cats, periods,
                                 ["Period", "Income", "Expenses", "Net"])
        resp = HttpResponse(pdf, content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="finwise-{scope}-report.pdf"'
        return resp
