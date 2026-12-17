import mimetypes
from datetime import date

from django.db.models import Count, Q, Sum
from django.http import FileResponse, Http404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.throttling import HeavyThrottle
from apps.core.utils import q

from . import services
from .filters import TransactionFilter
from .models import Account, Category, RecurringTransaction, Transaction
from .serializers import AccountSerializer, CategorySerializer, RecurringSerializer, TransactionSerializer


def err(message, code="invalid", http=status.HTTP_400_BAD_REQUEST, details=None):
    return Response({"error": {"code": code, "message": message, "details": details or {}}}, status=http)


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    filterset_fields = ["type"]
    search_fields = ["name"]
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Category.objects.none()
        return Category.objects.filter(user=self.request.user).annotate(transaction_count=Count("transactions"))

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def destroy(self, request, *args, **kwargs):
        cat = self.get_object()
        if cat.is_default:
            return err("Default categories cannot be deleted.", "protected", status.HTTP_409_CONFLICT)
        count = cat.transactions.count() + cat.recurring.count()
        if count:
            target_id = request.query_params.get("reassign_to")
            if not target_id:
                return err(f"This category is used by {count} item(s). Choose a category to move them to.",
                           "in_use", status.HTTP_409_CONFLICT, {"count": count})
            target = Category.objects.filter(user=request.user, pk=target_id, type=cat.type).exclude(pk=cat.pk).first()
            if not target:
                return err("Invalid replacement category.")
            cat.transactions.update(category=target)
            cat.recurring.update(category=target)
            from apps.budgets.models import Budget
            Budget.objects.filter(category=cat).delete()
        cat.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AccountViewSet(viewsets.ModelViewSet):
    serializer_class = AccountSerializer
    filterset_fields = ["type", "is_archived"]
    search_fields = ["name"]
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Account.objects.none()
        return Account.objects.filter(user=self.request.user)

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        if self.request.user.is_authenticated:
            ctx["balances"] = services.account_balances(self.request.user)
        return ctx

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def destroy(self, request, *args, **kwargs):
        acc = self.get_object()
        if acc.transactions.exists() or acc.incoming_transfers.exists() or acc.recurring.exists():
            return err("This account has transactions. Archive it instead of deleting.", "in_use", status.HTTP_409_CONFLICT)
        acc.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        acc = self.get_object()
        acc.is_archived = True
        acc.save(update_fields=["is_archived"])
        if acc.recurring.filter(is_active=True).exists():
            acc.recurring.filter(is_active=True).update(is_active=False)
        return Response(self.get_serializer(acc).data)

    @action(detail=True, methods=["post"])
    def unarchive(self, request, pk=None):
        acc = self.get_object()
        acc.is_archived = False
        acc.save(update_fields=["is_archived"])
        return Response(self.get_serializer(acc).data)


class TransactionViewSet(viewsets.ModelViewSet):
    serializer_class = TransactionSerializer
    filterset_class = TransactionFilter
    search_fields = ["description", "notes", "category__name", "account__name"]
    ordering_fields = ["date", "amount", "created_at"]
    ordering = ["-date", "-id"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Transaction.objects.none()
        return Transaction.objects.filter(user=self.request.user).select_related("account", "to_account", "category")

    def perform_destroy(self, instance):
        if instance.receipt:
            instance.receipt.delete(save=False)
        instance.delete()

    @action(detail=False, methods=["get"])
    def summary(self, request):
        """Totals for the currently filtered set (transfers excluded from income/expense)."""
        qs = self.filter_queryset(self.get_queryset())
        agg = qs.aggregate(
            income=Sum("amount", filter=Q(type="income")), expense=Sum("amount", filter=Q(type="expense")),
            count=Count("id"))
        income, expense = q(agg["income"]), q(agg["expense"])
        return Response({"income": income, "expense": expense, "net": income - expense, "count": agg["count"]})

    @action(detail=True, methods=["get"])
    def receipt(self, request, pk=None):
        txn = self.get_object()
        if not txn.receipt:
            raise Http404
        ctype = mimetypes.guess_type(txn.receipt.name)[0] or "application/octet-stream"
        return FileResponse(txn.receipt.open("rb"), content_type=ctype)

    @action(detail=False, methods=["get"], url_path="suggest-category")
    def suggest_category(self, request):
        ttype = request.query_params.get("type", "expense")
        cat = services.suggest_category(request.user, request.query_params.get("description", ""), ttype)
        return Response({"category": cat.id if cat else None, "category_name": cat.name if cat else None})

    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser],
            throttle_classes=[HeavyThrottle])
    def import_csv(self, request):
        from django.conf import settings
        f = request.FILES.get("file")
        if not f:
            return err("Attach a CSV file in the 'file' field.")
        if not f.name.lower().endswith(".csv"):
            return err("Only .csv files are supported.")
        if f.size > settings.MAX_IMPORT_BYTES:
            return err("CSV must be 2 MB or smaller.")
        default_account = Account.objects.filter(user=request.user, pk=request.data.get("account") or 0,
                                                 is_archived=False).first()
        truthy = lambda v: str(v).lower() in ("1", "true", "yes")
        try:
            result = services.import_csv(request.user, f.read(), default_account,
                                         dry_run=truthy(request.data.get("dry_run", "false")),
                                         allow_duplicates=truthy(request.data.get("allow_duplicates", "false")))
        except ValueError as exc:
            return err(str(exc))
        return Response(result, status=status.HTTP_200_OK if result["dry_run"] else status.HTTP_201_CREATED)


class RecurringViewSet(viewsets.ModelViewSet):
    serializer_class = RecurringSerializer
    filterset_fields = ["type", "is_active", "is_subscription", "frequency"]
    search_fields = ["description"]
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return RecurringTransaction.objects.none()
        return RecurringTransaction.objects.filter(user=self.request.user).select_related("account", "category")

    def perform_create(self, serializer):
        r = serializer.save(user=self.request.user)
        services.recompute_schedule(r)
        r.save()
        services.generate_due_transactions(self.request.user)

    def perform_update(self, serializer):
        r = serializer.save()
        services.recompute_schedule(r)
        r.save()
        if r.is_active:
            services.generate_due_transactions(self.request.user)

    @action(detail=True, methods=["post"])
    def pause(self, request, pk=None):
        r = self.get_object()
        r.is_active = False
        r.save(update_fields=["is_active"])
        return Response(self.get_serializer(r).data)

    @action(detail=True, methods=["post"])
    def resume(self, request, pk=None):
        r = self.get_object()
        if r.account.is_archived:
            return err("The account for this schedule is archived.")
        services.resume_recurring(r)
        services.generate_due_transactions(request.user)
        r.refresh_from_db()
        return Response(self.get_serializer(r).data)

    @action(detail=False, methods=["post"])
    def process(self, request):
        return Response({"created": services.generate_due_transactions(request.user)})

    @action(detail=False, methods=["get"])
    def upcoming(self, request):
        try:
            days = max(1, min(int(request.query_params.get("days", 14)), 90))
        except ValueError:
            return err("days must be an integer.")
        return Response(services.upcoming_occurrences(request.user, days))
