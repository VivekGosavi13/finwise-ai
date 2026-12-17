import re

from django.contrib.auth import password_validation
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User, UserProfile

CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
MAX_AVATAR_BYTES = 2 * 1024 * 1024


class UserSerializer(serializers.ModelSerializer):
    currency = serializers.CharField(source="profile.currency", read_only=True)
    theme = serializers.CharField(source="profile.theme", read_only=True)
    low_balance_threshold = serializers.DecimalField(
        source="profile.low_balance_threshold", max_digits=14, decimal_places=2, read_only=True, allow_null=True)
    budget_warning_percent = serializers.IntegerField(source="profile.budget_warning_percent", read_only=True)
    has_avatar = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "currency", "theme", "low_balance_threshold",
                  "budget_warning_percent", "has_avatar", "date_joined"]
        read_only_fields = fields

    def get_has_avatar(self, obj):
        return bool(obj.profile.avatar)


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    currency = serializers.CharField(max_length=3, required=False, default="USD")

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_currency(self, value):
        value = value.upper()
        if not CURRENCY_RE.match(value):
            raise serializers.ValidationError("Use a 3-letter ISO currency code, e.g. USD.")
        return value

    def validate(self, attrs):
        candidate = User(email=attrs["email"], first_name=attrs.get("first_name", ""), last_name=attrs.get("last_name", ""))
        try:
            password_validation.validate_password(attrs["password"], candidate)
        except Exception as exc:  # DjangoValidationError
            raise serializers.ValidationError({"password": list(getattr(exc, "messages", [str(exc)]))})
        return attrs

    def create(self, validated):
        currency = validated.pop("currency")
        user = User.objects.create_user(**validated)
        user.profile.currency = currency
        user.profile.save(update_fields=["currency"])
        return user


class ProfileUpdateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    currency = serializers.CharField(max_length=3, required=False)
    theme = serializers.ChoiceField(choices=["dark", "light"], required=False)
    low_balance_threshold = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, allow_null=True, min_value=0)
    budget_warning_percent = serializers.IntegerField(required=False, min_value=1, max_value=99)
    avatar = serializers.ImageField(required=False, allow_null=True)
    remove_avatar = serializers.BooleanField(required=False, default=False)

    def validate_currency(self, value):
        value = value.upper()
        if not CURRENCY_RE.match(value):
            raise serializers.ValidationError("Use a 3-letter ISO currency code, e.g. USD.")
        return value

    def validate_avatar(self, value):
        if value and value.size > MAX_AVATAR_BYTES:
            raise serializers.ValidationError("Avatar must be 2 MB or smaller.")
        return value

    def save(self, user):
        data = self.validated_data
        for f in ("first_name", "last_name"):
            if f in data:
                setattr(user, f, data[f])
        user.save()
        profile = user.profile
        for f in ("currency", "theme", "low_balance_threshold", "budget_warning_percent"):
            if f in data:
                setattr(profile, f, data[f])
        if data.get("remove_avatar") and profile.avatar:
            profile.avatar.delete(save=False)
            profile.avatar = None
        if data.get("avatar"):
            if profile.avatar:
                profile.avatar.delete(save=False)
            profile.avatar = data["avatar"]
        profile.save()
        return user


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value):
        try:
            password_validation.validate_password(value, self.context["request"].user)
        except Exception as exc:
            raise serializers.ValidationError(list(getattr(exc, "messages", [str(exc)])))
        return value


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True)


class EmailTokenSerializer(TokenObtainPairSerializer):
    username_field = "email"

    def validate(self, attrs):
        attrs["email"] = attrs["email"].strip().lower()
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data
