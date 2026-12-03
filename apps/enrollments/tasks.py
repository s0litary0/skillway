from datetime import timedelta
from smtplib import SMTPException

from celery import shared_task
from django.core.cache import cache
from django.core.mail import send_mail
from django.utils import timezone

from apps.enrollments.models import Enrollment


# A student is "inactive" if there was no progress during this time
INACTIVE_DAYS: int = 7
REMINDER_CACHE_KEY: str = "enrollments:reminded:{enrollment_id}"


@shared_task(
    name="enrollments.send_enrollment_welcome_email",
    autoretry_for=(SMTPException, ConnectionError),
    retry_backoff=True,
    max_retries=3,
)
def send_enrollment_welcome_email(enrollment_id: int) -> bool:
    """Delayed task: greet the student after the enrollment"""

    # We pass only the id to the task and read fresh data from the database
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
        from_email=None,  # None means DEFAULT_FROM_EMAIL from settings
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
    """Delayed task: congratulate the student who completed the course"""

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
    """Periodic task: remind students who stopped learning"""

    border = timezone.now() - timedelta(days=INACTIVE_DAYS)

    # Active enrollments without any changes for the last INACTIVE_DAYS days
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
        # The key in Redis means: we already reminded this student recently
        if cache.get(key):
            continue

        send_mail(
            subject=f"Continue your course: {enrollment.course.name}",
            message=f"Your progress is {enrollment.progress}%. Come back and continue!",
            from_email=None,
            recipient_list=[enrollment.student.email],
        )
        # Remember the reminder, so the student gets it not more than once a week
        cache.set(key, True, 60 * 60 * 24 * INACTIVE_DAYS)
        sent += 1

    return sent
