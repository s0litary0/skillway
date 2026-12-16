from django.db.models import Count, Q
from django.utils.translation import gettext as _

from apps.attempts.models import TestQuestionAttempt
from apps.lessons.models import TestQuestion


def get_attempt_result(
    attempt_id: int,
    user,
) -> dict:
    attempt = (
        TestQuestionAttempt.objects
        .select_related("test_question_block")
        .filter(
            pk=attempt_id,
            user=user,
            deleted_at__isnull=True,
            test_question_block__deleted_at__isnull=True,
            status=TestQuestionAttempt.Status.COMPLETED,
        )
        .first()
    )

    if attempt is None:
        raise ValueError(_("Attempt not found."))

    total_questions = TestQuestion.objects.filter(
        block=attempt.test_question_block,
        deleted_at__isnull=True,
    ).count()

    answer_stats = (
        attempt.answers
        .filter(
            deleted_at__isnull=True,
            test_question__deleted_at__isnull=True,
            test_question__block=attempt.test_question_block,
        )
        .aggregate(
            total_answered=Count("id"),
            correct_answers=Count(
                "id",
                filter=Q(is_correct=True),
            ),
        )
    )

    total_answered = answer_stats["total_answered"] or 0
    correct_answers = answer_stats["correct_answers"] or 0

    incorrect_answers = total_answered - correct_answers
    unanswered_questions = max(
        total_questions - total_answered,
        0,
    )

    percentage = (
        round(
            correct_answers / total_questions * 100,
            2,
        )
        if total_questions
        else 0
    )

    return {
        "attempt_id": attempt.pk,
        "total_questions": total_questions,
        "total_answered": total_answered,
        "correct_answers": correct_answers,
        "incorrect_answers": incorrect_answers,
        "unanswered_questions": unanswered_questions,
        "percentage": percentage,
    }