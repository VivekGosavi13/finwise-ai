import mimetypes

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.http import FileResponse, Http404
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema, OpenApiParameter
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.core.throttling import AuthThrottle

from .models import User
from .serializers import (ChangePasswordSerializer, EmailTokenSerializer, PasswordResetConfirmSerializer,
                          PasswordResetRequestSerializer, ProfileUpdateSerializer, RegisterSerializer,
                          UserSerializer)


@extend_schema(request=RegisterSerializer, responses=OpenApiTypes.OBJECT, auth=[])
class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthThrottle]

    def post(self, request):
        ser = RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = ser.save()
        refresh = RefreshToken.for_user(user)
        return Response({"user": UserSerializer(user).data, "access": str(refresh.access_token),
                         "refresh": str(refresh)}, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthThrottle]
    serializer_class = EmailTokenSerializer


class RefreshView(TokenRefreshView):
    throttle_classes = [AuthThrottle]


@extend_schema(request={"application/json": {"type": "object", "properties": {"refresh": {"type": "string"}}}}, responses={204: None})
class LogoutView(APIView):
    def post(self, request):
        token = request.data.get("refresh")
        if token:
            try:
                RefreshToken(token).blacklist()
            except TokenError:
                pass  # already invalid/expired: nothing to revoke
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(request=ProfileUpdateSerializer, responses=UserSerializer)
class MeView(APIView):
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        ser = ProfileUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        user = ser.save(request.user)
        return Response(UserSerializer(user).data)

    def delete(self, request):
        """Permanently delete the account and all data. Requires the current password."""
        password = request.data.get("password", "")
        if not request.user.check_password(password):
            return Response({"error": {"code": "invalid_password", "message": "Password is incorrect.", "details": {}}},
                            status=status.HTTP_400_BAD_REQUEST)
        profile = request.user.profile
        if profile.avatar:
            profile.avatar.delete(save=False)
        for t in request.user.transactions.exclude(receipt=""):
            t.receipt.delete(save=False)
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(responses=OpenApiTypes.BINARY)
class AvatarView(APIView):
    def get(self, request):
        avatar = request.user.profile.avatar
        if not avatar:
            raise Http404
        ctype = mimetypes.guess_type(avatar.name)[0] or "application/octet-stream"
        return FileResponse(avatar.open("rb"), content_type=ctype)


@extend_schema(request=ChangePasswordSerializer, responses=OpenApiTypes.OBJECT)
class ChangePasswordView(APIView):
    throttle_classes = [AuthThrottle]

    def post(self, request):
        ser = ChangePasswordSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        request.user.set_password(ser.validated_data["new_password"])
        request.user.save()
        return Response({"detail": "Password updated."})


@extend_schema(request=PasswordResetRequestSerializer, responses=OpenApiTypes.OBJECT, auth=[])
class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthThrottle]

    def post(self, request):
        ser = PasswordResetRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        email = ser.validated_data["email"].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            link = f"{settings.FRONTEND_URL}/reset-password?uid={uid}&token={token}"
            send_mail("Reset your FinWise AI password",
                      f"Use this link to reset your password (valid for 1 hour):\n\n{link}\n\n"
                      "If you did not request this, you can ignore this email.",
                      settings.DEFAULT_FROM_EMAIL, [user.email])
        # Same response whether or not the account exists (no user enumeration).
        return Response({"detail": "If an account exists for that email, a reset link has been sent."})


@extend_schema(request=PasswordResetConfirmSerializer, responses=OpenApiTypes.OBJECT, auth=[])
class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [AuthThrottle]

    def post(self, request):
        from django.contrib.auth import password_validation
        from django.core.exceptions import ValidationError as DjValidationError
        ser = PasswordResetConfirmSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        invalid = Response({"error": {"code": "invalid_token", "message": "This reset link is invalid or has expired.",
                                      "details": {}}}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(pk=force_str(urlsafe_base64_decode(ser.validated_data["uid"])))
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            return invalid
        if not default_token_generator.check_token(user, ser.validated_data["token"]):
            return invalid
        try:
            password_validation.validate_password(ser.validated_data["new_password"], user)
        except DjValidationError as exc:
            return Response({"error": {"code": "validation_error", "message": exc.messages[0],
                                       "details": {"new_password": exc.messages}}}, status=400)
        user.set_password(ser.validated_data["new_password"])
        user.save()
        return Response({"detail": "Password has been reset. You can now sign in."})


@extend_schema(responses=OpenApiTypes.OBJECT)
class ExportDataView(APIView):
    """Full JSON backup of the signed-in user's data."""

    def get(self, request):
        from apps.budgets.models import Budget
        from apps.finance.models import Account, Category, RecurringTransaction, Transaction
        from apps.savings.models import GoalContribution, SavingsGoal
        u = request.user
        def rows(qs, fields):
            return list(qs.values(*fields))
        data = {
            "exported_for": u.email,
            "accounts": rows(Account.objects.filter(user=u), ["id", "name", "type", "opening_balance", "is_archived"]),
            "categories": rows(Category.objects.filter(user=u), ["id", "name", "type", "icon", "color", "is_default"]),
            "transactions": rows(Transaction.objects.filter(user=u).order_by("date", "id"),
                                 ["id", "type", "amount", "account_id", "to_account_id", "category_id", "date",
                                  "description", "payment_method", "notes", "created_at"]),
            "budgets": rows(Budget.objects.filter(user=u), ["id", "month", "category_id", "amount"]),
            "goals": rows(SavingsGoal.objects.filter(user=u),
                          ["id", "name", "description", "target_amount", "target_date", "is_archived"]),
            "goal_contributions": rows(GoalContribution.objects.filter(goal__user=u),
                                       ["id", "goal_id", "kind", "amount", "date", "note"]),
            "recurring": rows(RecurringTransaction.objects.filter(user=u),
                              ["id", "type", "amount", "description", "frequency", "start_date", "end_date",
                               "is_active", "is_subscription"]),
        }
        resp = Response(data)
        resp["Content-Disposition"] = 'attachment; filename="finwise-backup.json"'
        return resp
