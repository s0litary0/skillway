
from django.db import transaction
from django.utils.translation import gettext as _

from apps.attempts.models import TestQuestionAttempt
from apps.lessons.models import LessonBlock
from apps.attempts.tasks import send_attempt_result_email



@transaction.atomic
def create_attempt(user, block_id: int) -> TestQuestionAttempt:
    """
    Create a new attempt for a test questions block.
    """

    block = LessonBlock.objects.select_related(
        "lesson",
        "lesson__course"
    ).filter(
        pk=block_id,
        deleted_at__isnull=True,
        lesson__deleted_at__isnull=True,
        lesson__course__deleted_at__isnull=True,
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

    return TestQuestionAttempt.objects.select_related(
        "user",
        "test_question_block",
    ).get(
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

    return TestQuestionAttempt.objects.select_related(
        "test_question_block"
    ).get(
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

@transaction.atomic
def finish_attempt(
        attempt: TestQuestionAttempt, 
        language: str
    ) -> None:
    """Complete the attempt and email the result."""

    locked_attempt = (
        TestQuestionAttempt.objects
        .select_for_update()
        .get(
            pk=attempt.pk,
            deleted_at__isnull=True,
        )
    )

    if locked_attempt.status != TestQuestionAttempt.Status.IN_PROGRESS:
        raise ValueError(_("This attempt is already completed."))

    locked_attempt.status = TestQuestionAttempt.Status.COMPLETED

    locked_attempt.save(update_fields=["status"])

    transaction.on_commit(
        lambda: send_attempt_result_email.delay(locked_attempt.pk, language),
        robust=True,
    )
