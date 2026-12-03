from datetime import timedelta
from smtplib import SMTPException

from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from apps.attempts.models import TestQuestionAttempt
from apps.attempts.services.result_service import get_attempt_result

STALE_AFTER = timedelta(hours=24)


@shared_task(
    name="attempts.send_result_email",
    autoretry_for=(SMTPException, ConnectionError),
    retry_backoff=True,
    max_retries=3,
)
def send_attempt_result_email(attempt_id, language="en"):
    attempt = TestQuestionAttempt.objects.select_related("user").filter(
        pk=attempt_id, deleted_at__isnull=True
    ).first()
    if attempt is None:
        return
    result = get_attempt_result(attempt.pk, attempt.user)
    with translation.override(language):
        send_mail(
            subject=_("Your test result"),
            message=_("Correct answers: %(correct)s of %(total)s (%(percentage)s%%)") % {
                "correct": result["correct_answers"],
                "total": result["total_questions"],
                "percentage": result["percentage"],
            },
            from_email=None,
            recipient_list=[attempt.user.email],
        )


@shared_task(name="attempts.close_stale_attempts")
def close_stale_attempts():
    return TestQuestionAttempt.objects.filter(
        status=TestQuestionAttempt.Status.IN_PROGRESS,
        deleted_at__isnull=True,
        created_at__lt=timezone.now() - STALE_AFTER,
    ).update(status=TestQuestionAttempt.Status.COMPLETED)