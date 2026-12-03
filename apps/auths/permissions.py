from django.contrib.auth.base_user import AbstractBaseUser
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.auths.models import User


class IsUserOwner(BasePermission):
    def has_object_permission(
        self,
        request: Request,
        view: APIView,
        obj: User,
    )-> bool:
        return bool( request.user.is_authenticated
            and request.user.pk == obj.pk
                     )


class IsUserOwnerOrAdmin(BasePermission):
    """
    Allow owners and staff users to access user objects.
    """

    def has_object_permission(
            self,
            request: Request,
            view: APIView,
            obj: User,
    ) -> bool:
        return bool(
            request.user.is_authenticated
            and (
                request.user.is_authenticated
                and (
                request.user.pk == obj.pk
                or request.user.is_staff
                )
            )
        )