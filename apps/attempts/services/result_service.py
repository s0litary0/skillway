
from django.db.models import Count, Q

from apps.attempts.models import TestQuestionAttempt
from apps.lessons.models import TestQuestion

from django.utils.translation import gettext as _

def get_attempt_result(attempt_id: int, user) -> dict:
    """
    Calculate the result of a user's test attempt.
    """

    attempt = TestQuestionAttempt.objects.filter(
        pk=attempt_id,
        user=user,
        deleted_at__isnull=True,
        test_question_block__deleted_at__isnull=True,
    ).first()

    if attempt is None:
        raise ValueError(_("Attempt not found."))

    total_questions = TestQuestion.objects.filter(
        block=attempt.test_question_block,
        deleted_at__isnull=True,
    ).count()

    answers = attempt.answers.filter(
        deleted_at__isnull=True,
        test_question__deleted_at__isnull=True,
    )

    answer_stats = answers.aggregate(
        total_answered=Count("id"),
        correct_answers=Count(
            "id",
            filter=Q(is_correct=True),
        ),
    )

    total_answered = answer_stats["total_answered"]
    correct_answers = answer_stats["correct_answers"]
    incorrect_answers = total_answered - correct_answers

    percentage = (
        round(correct_answers / total_questions * 100, 2)
        if total_questions > 0
        else 0
    )

    return {
        "attempt_id": attempt.id,
        "total_questions": total_questions,
        "total_answered": total_answered,
        "correct_answers": correct_answers,
        "incorrect_answers": incorrect_answers,
        "unanswered_questions": total_questions - total_answered,
        "percentage": percentage,
    }
