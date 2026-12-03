from typing import Any

from django.utils.translation import gettext

from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.request import Request as DRFRequest

from apps.lessons.models import Lesson
from apps.auths.models import User


class IsLessonCompleted(BasePermission):
    """Allow access only for users that completed given lesson"""

    message = gettext("Permission denied! You didn't complete this lesson.")

    def has_object_permission(
        self, request: DRFRequest, view: Any, obj: Lesson
    ) -> bool:
        """Returns true if user have completed lesson"""

        user: User = request.user

        return bool(
            user and 
            user.is_authenticated and 
            obj.progress.is_completed
        )


class IsLessonCompletedOrStaff(BasePermission):
    """Allow access only for users that completed given lesson or staff"""

    message = gettext("Permission denied! You didn't complete this lesson.")

    def has_object_permission(
        self, request: DRFRequest, view: Any, obj: Lesson
    ) -> bool:
        """Returns True if user have completed lesson"""

        user: User = request.user
        has_completed = obj.progress.filter(
            enrollment__student=user.pk,
            is_completed=True
        )

        return bool(
            user and 
            user.is_authenticated and 
            has_completed or
            user.is_staff
        )


class IsTeacher(BasePermission):
    """Allow access only if user is enrolled"""

    message = gettext("Permission denied! You are not teacher.")

    def has_permission(self, request: DRFRequest, view: Any) -> bool:
        """Returns True only if user is teacher or readonly"""

        user: User = request.user

        return bool( 
            user and
            user.is_authenticated and
            user.role == User.Role.TEACHER
        )


class IsLessonOwner(BasePermission):
    """Allow acces only if user is author of this lesson"""

    message = gettext("Permission denied! You are not author of this lesson.")

    def has_object_permission(self, request: DRFRequest, view: Any, obj: Lesson) -> bool:
        """Returns True iff user is lesson author"""

        user: User = request.user
        
        return bool(
            user and
            user.is_authenticated and
            user.role == User.Role.TEACHER and 
            user == obj.course.author
        )