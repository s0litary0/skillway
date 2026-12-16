from typing import Any

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError, transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.auths.models import User


class UserDetailSerializer(serializers.ModelSerializer):
    """GET: one user profile."""

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "avatar",
            "bio",
            "role",
            "created_at",
        )
        read_only_fields = fields

class UserListSerializer(serializers.Serializer):
    """GET: users list for staff, with annotated counters."""
    full_name = serializers.CharField(source="get_full_name", read_only=True)
    courses_count = serializers.IntegerField(read_only=True)
    enrollments_counts = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "role",
            "courses_count",
            "enrollments_count",
            "created_at",
        )

class UserListFiltersSerializer(serializers.Serializer):
    """Query params of their users list."""

    ORDERING_CHOICES = ("newest", "oldest", "email", "courses")

    search = serializers.CharField(required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=User.Role.choices, required=False)
    ordering = serializers.ChoiceField(choices=ORDERING_CHOICES, default="newest")

class UserRegisterSerializer(serializers.ModelSerializer):
    """POST: registration"""

    email = serializers.EmailField(max_length=User.EMAIL_MAX_LENGTH)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "password")
        read_only_fields = ("id",)

    def validate_email(self, value: str) -> str:
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(_("Email already exists"))
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = User(
            email=attrs["email"],
            first_name=attrs.get("first_name", ""),
            last_name=attrs.get("last_name", ""),
        )
        validate_password(attrs["password"], user=user)
        return attrs

    def create(self, validated_data: dict[str, Any]) -> User:
        try:
            with transaction.atomic():
                return User.objects.create_user(**validated_data)
        except IntegrityError:
            raise serializers.ValidationError(
                {"email": _("Email already exists.")}
            )

class UserLoginSerializer(serializers.Serializer):
    """POST: login with email and password."""

    email = serializers.EmailField(max_length=User.EMAIL_MAX_LENGTH)
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = authenticate(
            request=self.context.get("request"),
            email=attrs["email"].lower(),
            password=attrs["password"],
        )
        if user is None or not user.is_active:
            raise serializers.ValidationError(
                _("Invalid email or password.")
            )
        attrs["user"] = user
        return attrs


class UserUpdateSerializer(serializers.ModelSerializer):
    """PATCH: profile fields the owner may change."""

    class Meta:
        model = User
        fields = ("first_name", "last_name", "avatar", "bio")


class LogoutSerializer(serializers.Serializer):
    """POST: refresh token to blacklist."""

    refresh = serializers.CharField()

    def validate_refresh(self, value: str) -> RefreshToken:
        try:
            token = RefreshToken(value)
        except TokenError:
            raise serializers.ValidationError(
                _("Token is invalid or expired.")
            )

        user = self.context["request"].user
        if str(token.get("user_id")) != str(user.pk):
            raise serializers.ValidationError(
                _("Token belongs to another user.")
            )
        return token


class PasswordChangeSerializer(serializers.Serializer):
    """POST: change password of the current user."""

    old_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_old_password(self, value: str) -> str:
        user: User = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError(_("Old password is incorrect."))
        return value

    def validate_new_password(self, value: str) -> str:
        validate_password(value, user=self.context["request"].user)
        return value


class PasswordResetRequestSerializer(serializers.Serializer):
    """POST: ask for a reset code by email."""

    email = serializers.EmailField(max_length=User.EMAIL_MAX_LENGTH)

    def validate_email(self, value: str) -> str:
        return value.lower()


class PasswordResetConfirmSerializer(serializers.Serializer):
    """POST: set a new password with the code from email."""

    email = serializers.EmailField(max_length=User.EMAIL_MAX_LENGTH)
    code = serializers.RegexField(
        regex=r"^\d{6}$",
        error_messages={"invalid": _("Code must contain 6 digits.")},
    )
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_email(self, value: str) -> str:
        return value.lower()

    def validate_new_password(self, value: str) -> str:
        validate_password(value)
        return value