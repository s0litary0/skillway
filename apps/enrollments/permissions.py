from typing import Any

from django.utils.translation import gettext_lazy as _

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request as DRFRequest
from rest_framework.views import APIView

from apps.enrollments.models import (
    Enrollment,
    LessonBlockProgress,
    LessonProgress,
)


# everything that belongs to some enrollment
EnrollmentRelated = Enrollment | LessonProgress | LessonBlockProgress


def get_enrollment(obj: EnrollmentRelated) -> Enrollment:
    """All 3 models are linked to enrollment, so we find it here."""

    if isinstance(obj, LessonBlockProgress):
        return obj.lesson_progress.enrollment
    if isinstance(obj, LessonProgress):
        return obj.enrollment
    return obj


class IsEnrollmentOwnerOrStaff(BasePermission):
    """You can only touch your own stuff."""

    message = _("Permission denied! This is not your enrollment.")

    def has_permission(self, request: DRFRequest, view: APIView) -> bool:
        """First check: user has to be logged in."""

        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(
        self, request: DRFRequest, view: APIView, obj: Any
    ) -> bool:
        """Second check: is it yours? Staff can see everything."""

        return bool(
            request.user.is_staff
            or get_enrollment(obj).student_id == request.user.id
        )


class IsEnrollmentActiveOrReadOnly(BasePermission):
    """If the course is dropped or finished, you can only read."""

    message = _("Permission denied! Enrollment is not active.")

    def has_object_permission(
        self, request: DRFRequest, view: APIView, obj: Any
    ) -> bool:
        # GET requests don't change anything, so allow them
        if request.method in SAFE_METHODS:
            return True

        return get_enrollment(obj).status == Enrollment.Status.ACTIVE
