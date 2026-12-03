
from django.db import transaction

from apps.attempts.models import TestQuestionAttempt
from apps.lessons.models import LessonBlock
from apps.attempts.tasks import send_attempt_result_email

from django.utils.translation import gettext as _

@transaction.atomic
def create_attempt(user, block_id: int) -> TestQuestionAttempt:
    """
    Create a new attempt for a test questions block.
    """

    block = LessonBlock.objects.filter(
        pk=block_id,
        deleted_at__isnull=True,
    ).first()

    if block is None:
        raise ValueError(_("Test question block not found."))

    if block.type != LessonBlock.Type.TEST_QUESTIONS:
        raise ValueError(_("This block is not a test questions block."))

    return TestQuestionAttempt.objects.create(
        user=user,
        test_question_block=block,
    )


def get_attempt_by_id(attempt_id: int) -> TestQuestionAttempt:
    """
    Get an active attempt by its ID.
    """

    return TestQuestionAttempt.objects.get(
        pk=attempt_id,
        deleted_at__isnull=True,
    )


def get_user_attempts(user):
    """
    Get all active attempts belonging to a user.
    """

    return (
        TestQuestionAttempt.objects
        .filter(
            user=user,
            deleted_at__isnull=True,
            test_question_block__deleted_at__isnull=True,
        )
        .select_related("test_question_block")
        .order_by("-created_at")
    )


def get_user_attempt_by_id(
    user,
    attempt_id: int,
) -> TestQuestionAttempt:
    """
    Get an active attempt belonging to a specific user.
    """

    return TestQuestionAttempt.objects.get(
        pk=attempt_id,
        user=user,
        deleted_at__isnull=True,
        test_question_block__deleted_at__isnull=True,
    )


@transaction.atomic
def delete_attempt(attempt: TestQuestionAttempt) -> None:
    """
    Soft-delete an attempt.
    """

    attempt.delete()

def finish_attempt(attempt, language):
    """Complete the attempt and email the result."""

    updated = TestQuestionAttempt.objects.filter(
        pk=attempt.pk, status=TestQuestionAttempt.Status.IN_PROGRESS
    ).update(status=TestQuestionAttempt.Status.COMPLETED)
    if not updated:
        raise ValueError(_("This attempt is already completed."))
    transaction.on_commit(
        lambda: send_attempt_result_email.delay(attempt.pk, language),
        robust=True,
    )
