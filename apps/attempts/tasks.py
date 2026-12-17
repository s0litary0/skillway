from datetime import timedelta
from smtplib import SMTPException
from typing import Any

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from apps.attempts.models import TestQuestionAttempt
from apps.attempts.services.result_service import (
    get_attempt_result,
)


STALE_AFTER = timedelta(hours=24)


@shared_task(
    name="attempts.send_result_email",
    autoretry_for=(
        SMTPException,
        ConnectionError,
    ),
    retry_backoff=True,
    max_retries=3,
)
def send_attempt_result_email(
    attempt_id: int,
    language: str = "en",
) -> dict[str, Any]:
    attempt = (
        TestQuestionAttempt.objects
        .select_related("user")
        .filter(
            pk=attempt_id,
            deleted_at__isnull=True,
            status=TestQuestionAttempt.Status.COMPLETED,
        )
        .first()
    )

    if attempt is None:
        return {
            "status": "skipped",
            "reason": "attempt_not_found_or_not_completed",
        }

    if not attempt.user.email:
        return {
            "status": "skipped",
            "reason": "user_email_missing",
        }

    result = get_attempt_result(
        attempt.pk,
        attempt.user,
    )

    with translation.override(language):
        send_mail(
            subject=_("Your test result"),
            message=_(
                "Correct answers: %(correct)s "
                "of %(total)s (%(percentage)s%%)"
            ) % {
                "correct": result["correct_answers"],
                "total": result["total_questions"],
                "percentage": result["percentage"],
            },
            from_email=None,
            recipient_list=[attempt.user.email],
            fail_silently=False,
        )

    return {
        "status": "sent",
        "attempt_id": attempt.pk,
    }


@shared_task(
    name="attempts.close_stale_attempts",
)
def close_stale_attempts() -> dict[str, int]:
    cutoff = timezone.now() - STALE_AFTER

    stale_ids = list(
        TestQuestionAttempt.objects.filter(
            status=TestQuestionAttempt.Status.IN_PROGRESS,
            deleted_at__isnull=True,
            created_at__lt=cutoff,
        ).values_list("pk", flat=True)
    )

    closed = 0

    for attempt_id in stale_ids:
        updated = TestQuestionAttempt.objects.filter(
            pk=attempt_id,
            status=TestQuestionAttempt.Status.IN_PROGRESS,
            deleted_at__isnull=True,
        ).update(
            status=TestQuestionAttempt.Status.COMPLETED,
        )
        closed += updated

    return {
        "found": len(stale_ids),
        "closed": closed,
    }