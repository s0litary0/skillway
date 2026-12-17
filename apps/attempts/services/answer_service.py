from django.db import IntegrityError, transaction
from django.utils.translation import gettext as _

from apps.attempts.models import (
    TestQuestionAttempt,
    TestQuestionAttemptAnswer,
)
from apps.lessons.models import (
    TestQuestion,
    TestQuestionAnswer,
)


def validate_answer(
    user,
    attempt_id: int,
    question_id: int,
    selected_answer_id: int,
):
    attempt = TestQuestionAttempt.objects.filter(
        pk=attempt_id,
        user=user,
        deleted_at__isnull=True,
    ).first()

    if attempt is None:
        raise ValueError(_("Attempt not found."))

    if attempt.status != TestQuestionAttempt.Status.IN_PROGRESS:
        raise ValueError(_("This attempt is already completed."))

    question = TestQuestion.objects.filter(
        pk=question_id,
        block_id=attempt.test_question_block_id,
        deleted_at__isnull=True,
        block__deleted_at__isnull=True,
    ).first()

    if question is None:
        raise ValueError(
            _("Question not found in this attempt's block.")
        )

    option = TestQuestionAnswer.objects.filter(
        pk=selected_answer_id,
        test_question_id=question.pk,
        deleted_at__isnull=True,
    ).first()

    if option is None:
        raise ValueError(
            _("Selected answer not found for this question.")
        )

    return attempt, question, option


def _lock_open_attempt(attempt_id: int):
    attempt = (
        TestQuestionAttempt.objects
        .select_for_update()
        .filter(
            pk=attempt_id,
            deleted_at__isnull=True,
        )
        .first()
    )

    if attempt is None:
        raise ValueError(_("Attempt not found."))

    if attempt.status != TestQuestionAttempt.Status.IN_PROGRESS:
        raise ValueError(_("This attempt is already completed."))

    return attempt


@transaction.atomic
def submit_answer(
    user,
    attempt_id: int,
    question_id: int,
    selected_answer_id: int,
) -> TestQuestionAttemptAnswer:
    attempt = _lock_open_attempt(attempt_id)

    if attempt.user_id != user.pk:
        raise ValueError(
            _("You are not the owner of this attempt.")
        )

    _validated_attempt, question, option = validate_answer(
        user,
        attempt_id,
        question_id,
        selected_answer_id,
    )

    already_answered = (
        TestQuestionAttemptAnswer.objects.filter(
            test_question_attempt=attempt,
            test_question=question,
            deleted_at__isnull=True,
        ).exists()
    )

    if already_answered:
        raise ValueError(
            _("This question is already answered.")
        )

    try:
        return TestQuestionAttemptAnswer.objects.create(
            test_question_attempt=attempt,
            test_question=question,
            selected_options=option.pk,
            is_correct=option.is_correct,
        )
    except IntegrityError as error:
        raise ValueError(
            _("This question is already answered.")
        ) from error


@transaction.atomic
def update_answer(
    user,
    answer: TestQuestionAttemptAnswer,
    selected_answer_id: int,
) -> TestQuestionAttemptAnswer:
    attempt = _lock_open_attempt(
        answer.test_question_attempt_id
    )

    if attempt.user_id != user.pk:
        raise ValueError(
            _("You are not the owner of this attempt.")
        )

    _validated_attempt, _validated_question, option = validate_answer(
        user,
        attempt.pk,
        answer.test_question_id,
        selected_answer_id,
    )

    answer.selected_options = option.pk
    answer.is_correct = option.is_correct
    answer.save(
        update_fields=[
            "selected_options",
            "is_correct",
        ]
    )

    return answer


def get_attempt_answers(attempt_id: int, user):
    return (
        TestQuestionAttemptAnswer.objects
        .filter(
            test_question_attempt__pk=attempt_id,
            test_question_attempt__user=user,
            test_question_attempt__deleted_at__isnull=True,
            test_question__deleted_at__isnull=True,
            deleted_at__isnull=True,
        )
        .select_related(
            "test_question_attempt",
            "test_question",
        )
        .order_by("created_at")
    )


def get_answer_by_id(
    answer_id: int,
    user,
) -> TestQuestionAttemptAnswer:
    return (
        TestQuestionAttemptAnswer.objects
        .select_related(
            "test_question_attempt",
            "test_question",
        )
        .get(
            pk=answer_id,
            test_question_attempt__user=user,
            test_question_attempt__deleted_at__isnull=True,
            test_question__deleted_at__isnull=True,
            deleted_at__isnull=True,
        )
    )