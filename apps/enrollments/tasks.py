from datetime import timedelta
from smtplib import SMTPException

from celery import shared_task
from django.core.cache import cache
from django.core.mail import send_mail
from django.utils import timezone

from apps.enrollments.models import Enrollment


# after this many days we send a reminder
INACTIVE_DAYS: int = 7
REMINDER_CACHE_KEY: str = "enrollments:reminded:{enrollment_id}"


@shared_task(
    name="enrollments.send_enrollment_welcome_email",
    autoretry_for=(SMTPException, ConnectionError),
    retry_backoff=True,
    max_retries=3,
)
def send_enrollment_welcome_email(enrollment_id: int) -> bool:
    """Sends hello email after joining a course."""

    # celery gets only the id, we load the object here
    enrollment: Enrollment | None = (
        Enrollment.objects.select_related("course", "student")
        .filter(pk=enrollment_id, deleted_at__isnull=True)
        .first()
    )
    if enrollment is None:
        return False

    send_mail(
        subject=f"You are enrolled in the course: {enrollment.course.name}",
        message="Welcome! Open the first lesson and start learning.",
        from_email=None,  # None = default email from settings
        recipient_list=[enrollment.student.email],
    )
    return True


@shared_task(
    name="enrollments.send_course_completion_email",
    autoretry_for=(SMTPException, ConnectionError),
    retry_backoff=True,
    max_retries=3,
)
def send_course_completion_email(enrollment_id: int) -> bool:
    """Sends congrats email when course is finished."""

    enrollment: Enrollment | None = (
        Enrollment.objects.select_related("course", "student")
        .filter(pk=enrollment_id, deleted_at__isnull=True)
        .first()
    )
    if enrollment is None:
        return False

    send_mail(
        subject=f"Congratulations! You completed: {enrollment.course.name}",
        message="You have finished all lessons of the course.",
        from_email=None,
        recipient_list=[enrollment.student.email],
    )
    return True


@shared_task(name="enrollments.remind_inactive_students")
def remind_inactive_students() -> int:
    """Runs every day and reminds students who stopped studying."""

    border = timezone.now() - timedelta(days=INACTIVE_DAYS)

    # active courses where nothing happened for a while
    enrollments = Enrollment.objects.filter(
        status=Enrollment.Status.ACTIVE,
        updated_at__lt=border,
        deleted_at__isnull=True,
        course__deleted_at__isnull=True,
        student__is_active=True,
    ).select_related("course", "student")

    sent: int = 0
    for enrollment in enrollments:
        key: str = REMINDER_CACHE_KEY.format(enrollment_id=enrollment.pk)
        # already reminded, skip
        if cache.get(key):
            continue

        send_mail(
            subject=f"Continue your course: {enrollment.course.name}",
            message=(
                f"Your progress is {enrollment.progress}%. "
                "Come back and continue!"
            ),
            from_email=None,
            recipient_list=[enrollment.student.email],
        )
        # remember it so we don't spam every day
        cache.set(key, True, 60 * 60 * 24 * INACTIVE_DAYS)
        sent += 1

    return sent
