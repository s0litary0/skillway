
from django.db import transaction

from apps.attempts.models import (
    TestQuestionAttempt,
    TestQuestionAttemptAnswer,
)
from apps.lessons.models import TestQuestion, TestQuestionAnswer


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
        raise ValueError("Attempt not found.")

    question = TestQuestion.objects.filter(
        pk=question_id,
        block=attempt.test_question_block,
        deleted_at__isnull=True,
    ).first()

    if question is None:
        raise ValueError("Question not found in this attempt's block.")

    selected_answer = TestQuestionAnswer.objects.filter(
        pk=selected_answer_id,
        test_question=question,
        deleted_at__isnull=True,
    ).first()

    if selected_answer is None:
        raise ValueError("Selected answer not found for this question.")

    return attempt, question, selected_answer


@transaction.atomic
def submit_answer(
    user,
    attempt_id: int,
    question_id: int,
    selected_answer_id: int,
) -> TestQuestionAttemptAnswer:
    """
    Submit an answer to a question within a user's attempt.
    """

    attempt, question, selected_answer = validate_answer(
        user=user,
        attempt_id=attempt_id,
        question_id=question_id,
        selected_answer_id=selected_answer_id,
    )

    return TestQuestionAttemptAnswer.objects.create(
        test_question_attempt=attempt,
        test_question=question,
        selected_options=selected_answer.id,
        is_correct=selected_answer.is_correct,
    )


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
