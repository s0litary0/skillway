
from django.db import transaction

from apps.attempts.models import (
    TestQuestionAttempt,
    TestQuestionAttemptAnswer,
)
from apps.lessons.models import TestQuestion, TestQuestionAnswer

from django.db import IntegrityError 
from django.utils.translation import gettext as _

def validate_answer(
    user,
    attempt_id: int,
    question_id: int,
    selected_answer_id: int,
):
    """
    Validate attempt, question and selected answer.
    """

    attempt = TestQuestionAttempt.objects.filter(
        pk=attempt_id,
        user=user,
        deleted_at__isnull=True,
        test_question_block__deleted_at__isnull=True,
    ).first()

    if attempt is None:
        raise ValueError(_("Attempt not found."))

    question = TestQuestion.objects.filter(
        pk=question_id,
        block=attempt.test_question_block,
        deleted_at__isnull=True,
    ).first()

    if question is None:
        raise ValueError(_("Question not found in this attempt's block."))

    selected_answer = TestQuestionAnswer.objects.filter(
        pk=selected_answer_id,
        test_question=question,
        deleted_at__isnull=True,
    ).first()

    if selected_answer is None:
        raise ValueError(_("Selected answer not found for this question."))

    return attempt, question, selected_answer


def _lock_open_attempt(attempt_id):
    attempt = TestQuestionAttempt.objects.select_for_update().get(pk=attempt_id)
    if attempt.status != TestQuestionAttempt.Status.IN_PROGRESS:
        raise ValueError(_("This attempt is already completed."))


@transaction.atomic
def submit_answer(user, attempt_id, question_id, selected_answer_id):
    """Save a new answer within an open attempt."""

    attempt, question, option = validate_answer(
        user, attempt_id, question_id, selected_answer_id
    )

    _lock_open_attempt(attempt.pk)

    already_answered = TestQuestionAttemptAnswer.objects.filter(
        test_question_attempt=attempt,
        test_question=question,
        deleted_at__isnull=True,
    ).exists()

    if already_answered:
        raise ValueError(_("This question is already answered."))

    return TestQuestionAttemptAnswer.objects.create(
        test_question_attempt=attempt,
        test_question=question,
        selected_options=option.pk,
        is_correct=option.is_correct,
    )

@transaction.atomic
def update_answer(user, answer, selected_answer_id):
    """Change the selected option while the attempt is open."""
    _attempt, _question, option = validate_answer(
        user, answer.test_question_attempt_id, answer.test_question_id,
        selected_answer_id,
    )
    _lock_open_attempt(answer.test_question_attempt_id)
    answer.selected_options = option.pk
    answer.is_correct = option.is_correct
    answer.save(update_fields=["selected_options", "is_correct"])
    return answer


def get_attempt_answers(attempt_id: int, user):
    """
    Get all active answers belonging to a user's attempt.
    """

    return (
        TestQuestionAttemptAnswer.objects
        .filter(
            test_question_attempt__pk=attempt_id,
            test_question_attempt__user=user,
            test_question_attempt__deleted_at__isnull=True,
            test_question__deleted_at__isnull=True,
            deleted_at__isnull=True,
        )
        .select_related("test_question_attempt", "test_question")
        .order_by("created_at")
    )


def get_answer_by_id(answer_id: int, user) -> TestQuestionAttemptAnswer:
    """
    Get an active answer belonging to a specific user.
    """

    return TestQuestionAttemptAnswer.objects.get(
        pk=answer_id,
        test_question_attempt__user=user,
        test_question_attempt__deleted_at__isnull=True,
        test_question__deleted_at__isnull=True,
        deleted_at__isnull=True,
    )
