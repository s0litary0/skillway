from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.auths.models import User


class IsUserOwner(BasePermission):
    """Allow access only to the user's own object."""

    def has_object_permission(
        self,
        request: Request,
        view: APIView,
        obj: User,
    ) -> bool:
        return bool(
            request.user.is_authenticated
            and request.user.pk == obj.pk
        )


class IsUserOwnerOrAdmin(BasePermission):
    """Allow owners and staff users to access user objects."""

    def has_object_permission(
        self,
        request: Request,
        view: APIView,
        obj: User,
    ) -> bool:
        return bool(
            request.user.is_authenticated
            and (
                request.user.pk == obj.pk
                or request.user.is_staff
            )
        )


class IsTeacher(BasePermission):
    """Allow access only to users with the teacher role."""

    message = "Only teachers can do this."

    def has_permission(self, request: Request, view: APIView) -> bool:
        return bool(
            request.user.is_authenticated
            and request.user.role == User.Role.TEACHER
        )