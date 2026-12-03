from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.utils.translation import get_language, gettext as _
from django_ratelimit.decorators import ratelimit
from rest_framework import status, viewsets, response
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.auths import serializers
from apps.auths.models import User
from apps.auths.permissions import IsUserOwner
from apps.auths.serializers.users import (
    UserDetailSerializer,
    UserLoginSerializer,
    UserUpdateSerializer, UserRegisterSerializer,
)
from apps.auths.tasks import send_welcome_email
# Create your views here.


class UserViewSet(viewsets.ViewSet):
    authentication_classes = (JWTAuthentication,)
    permission_classes = (IsAuthenticated, IsUserOwner)
    lookup_value_regex = r"[0-9]+"

    @action(
        detail=False,
        methods=("post",),
        permission_classes=(AllowAny,),
        authentication_classes=(),
    )
    @method_decorator(
        ratelimit(
            group="auth.register",
            key="ip",
            rate='3/m',
            method="POST",
            block=False,
        )
    )
    def register(self, request:Request) -> Response:
        if getattr(request, "limited", False):
            return Response(
                {"detail": _("Too many requests. Try again later.")},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializer = UserRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user: User = serializer.save()
        user.set_password(serializer.validated_data["password"])
        user.save()
        language = get_language() or "en"
        transaction.on_commit(
            lambda: send_welcome_email.apply_async(
                args=(user.email, language),
                countdown=10,
            ),
            robust=True,
        )
        return Response(
            UserDetailSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=False,
        methods=("post",),
        permission_classes=(AllowAny,),
        authentication_classes=(),
    )
    @method_decorator(
        ratelimit(
            group="auth.login",
            key="ip",
            rate="5/m",
            method="POST",
            block=False,
        )
    )
    def login(self, request: Request) -> Response:
        if getattr(request, "limited", False):
            return Response(
                {"detail": _("Too many requests. Try again later.")},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        serializers = UserLoginSerializer(
            data=request.data,
            context={"request": request}
        )
        serializers.is_valid(raise_exception=True)
        user = serializers.validated_data["user"]
        refresh = RefreshToken.for_user(user)
        return Response(
            UserDetailSerializer(user).data,
            headers={
                "X-Access-Token": str(refresh.access_token),
                "X-Refresh-Token": str(refresh),
            },
        )

    @action(detail=False, methods=("get", "patch"))
    def me(self, request: Request) -> Response:
        user = request.user
        self.check_object_permissions(request, user)

        if request.method == "PATCH":
            serializers = UserUpdateSerializer(
                user,
                data=request.data,
                partial=True,
            )
            serializers.is_valid(raise_exception=True)
            serializer.save()

        return Response(UserDetailSerializer(user).data)

    def retrieve(self, request: Request, pk=None) -> Response:
        user = get_object_or_404(User, pk=pk, is_active=True)
        self.check_object_permissions(request, user)
        return Response(UserDetailSerializer(user).data)


class CustomTokenRefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs) -> Response:
        response = super().post(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            response["X-Access-Token"] = response.data.pop("access")
            if "refresh" in response.data:
                response["X-Refresh-Token"] = response.data.pop("refresh")
        return response