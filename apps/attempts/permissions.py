from typing import Any

from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import (
    SAFE_METHODS,
    BasePermission,
)
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.attempts.models import (
    TestQuestionAttempt,
    TestQuestionAttemptAnswer,
)


class IsAttemptOwner(BasePermission):
    """Allow access only to the owner of an attempt."""

    message = _("You are not the owner of this attempt.")

    def has_permission(
        self,
        request: Request,
        view: APIView,
    ) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
        )

    def has_object_permission(
        self,
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        if isinstance(obj, TestQuestionAttemptAnswer):
            attempt = obj.test_question_attempt
        elif isinstance(obj, TestQuestionAttempt):
            attempt = obj
        else:
            return False

        return attempt.user_id == request.user.pk


class IsAttemptInProgress(BasePermission):
    """Allow write operations only for active attempts."""

    message = _("This attempt is already completed.")

    def has_permission(
        self,
        request: Request,
        view: APIView,
    ) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
        )

    def has_object_permission(
        self,
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        if request.method in SAFE_METHODS:
            return True

        if isinstance(obj, TestQuestionAttemptAnswer):
            attempt = obj.test_question_attempt
        elif isinstance(obj, TestQuestionAttempt):
            attempt = obj
        else:
            return False

        return (
            attempt.status
            == TestQuestionAttempt.Status.IN_PROGRESS
            and attempt.deleted_at is None
        )