from smtplib import SMTPException

from celery import shared_task
from django.core.mail import send_mail

from apps.courses import services
from apps.courses.models import Course, Review


@shared_task(
    name="courses.notify_author_about_review",
    autoretry_for=(SMTPException, ConnectionError),
    retry_backoff=True,
    max_retries=3,
)
def notify_author_about_review(review_id: int) -> None:
    """delayed task"""

    review: Review | None = (
        Review.objects.select_related("course__author", "author")
        .filter(pk=review_id, deleted_at__isnull=True)
        .first()
    )
    if review is None:
        return

    author = review.course.author
    send_mail(
        subject=f"New review for your course: {review.course.name}",
        message=(
            f"{review.author.email} left a review with rating "
            f"{review.rating} and comment: {review.comment}"
        ),
        from_email=None,
        recipient_list=[author.email],
    )


@shared_task(
    name="courses.notify_students_course_updated",
    autoretry_for=(SMTPException, ConnectionError),
    retry_backoff=True,
    max_retries=3,
)
def notify_students_course_updated(course_id: int) -> int:
    """ "delayed task"""

    course: Course | None = Course.objects.filter(
        pk=course_id, deleted_at__isnull=True
    ).first()
    if course is None:
        return 0

    enrollments = course.enrollments.filter(
        status="active", deleted_at__isnull=True
    ).select_related("student")

    sent: int = 0
    for enrollment in enrollments:
        send_mail(
            subject=f"Course {course.name} was updated",
            message=(
                "The author of the course you are enrolled in "
                "has updated the course. Check it out!"
            ),
            from_email=None,
            recipient_list=[enrollment.student.email],
        )
        sent += 1
    return sent


@shared_task(name="courses.refresh_popular_courses_cache")
def refresh_popular_courses_cache() -> list[int]:
    """Count the popular courses and save them in the redis"""

    return services.refresh_popular_courses_cache()
