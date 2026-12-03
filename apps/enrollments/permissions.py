from typing import Any

from django.utils.translation import gettext_lazy as _

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request as DRFRequest

from apps.enrollments.models import (
    Enrollment,
    LessonBlockProgress,
    LessonProgress,
)

def get_enrollment(obj: Any) -> Enrollment:
    
    if isinstance(obj, LessonBlockProgress):
        return obj.lesson_progress.enrollment
    if isinstance(obj, LessonProgress):
        return obj.enrollment
    return obj

class IsEnrollmentOwnerOrStaff(BasePermission):
    
    message = _("Permission denied! This is not your enrollment.")
    
    def has_permission(self, request: DRFRequest, view: Any) -> bool:
        return bool(request.user and request.user.is_authenticated)
    
    def has_object_permission(self, request: DRFRequest, view: Any, obj: Any) -> bool:
        return bool(
            request.user.is_staff
            or get_enrollment(obj).student_id == request.user.id
        )

class IsEnrollmentActiveOrReadOnly(BasePermission):
    
    message = _("Permission denied! Enrollment is not active.")
    
    def has_object_permission(self, request: DRFRequest, view: Any, obj: Any) -> bool:
        
        if request.method in SAFE_METHODS:
            return True
        
        return get_enrollment(obj).status == Enrollment.Status.ACTIVE