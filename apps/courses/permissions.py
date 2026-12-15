from typing import Any

from django.utils.translation import gettext_lazy as _

from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.request import Request as DRFRequest


class IsStaffOrReadOnly(BasePermission):
    """Everybody can read, only staff create, upd or del (categories)"""

    message = _("Permission denied. Only staff can change this data.")

    def has_permission(self, request: DRFRequest, view: Any) -> bool:
        """Safe methods for everybody, other methods only for staff"""

        if request.method in SAFE_METHODS:
            return True

        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_staff
        )

    def has_object_permission(
        self, request: DRFRequest, view: Any, obj: Any
    ) -> bool:
        """Same rule for the obj"""

        return self.has_permission(request, view)


class IsAuthorOrStaff(BasePermission):
    """Change an object (course, review) only for its author or staff"""

    message = _("Permission denied. You are not the author of this object.")

    def has_permission(self, request: DRFRequest, view: Any) -> bool:
        """Only athenticated users"""

        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(
        self, request: DRFRequest, view: Any, obj: Any
    ) -> bool:
        """Return true if the user is the author of the object or staff"""

        user = request.user

        return bool(
            user
            and user.is_authenticated
            and (obj.author_id == user.id or user.is_staff)
        )
