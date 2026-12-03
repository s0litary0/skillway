from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.attempts.models import TestQuestionAttempt


class IsAttemptOwner(BasePermission):
    message = _("You are not the owner of this attempt.")

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        attempt = getattr(obj, "test_question_attempt", obj)
        return attempt.user_id == request.user.id


class IsAttemptInProgress(BasePermission):
    message = _("This attempt is already completed.")

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        attempt = getattr(obj, "test_question_attempt", obj)
        return attempt.status == TestQuestionAttempt.Status.IN_PROGRESS