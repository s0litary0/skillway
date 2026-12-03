from django.core.cache import cache
from django.db.models import Count
from django.utils import timezone

from apps.enrollments.models import Enrollment, LessonProgress
from apps.lessons.models import LessonBlock


# Cache keys: one report for every enrollment and one set of counters for every user
PROGRESS_CACHE_KEY: str = "enrollments:progress:{enrollment_id}"
STATS_CACHE_KEY: str = "enrollments:stats:{user_id}"
CACHE_TIMEOUT: int = 60 * 5  # 5 minutes


def get_progress_report(enrollment: Enrollment) -> dict[str, int]:
    """Progress report of one enrollment, cached in Redis"""

    key: str = PROGRESS_CACHE_KEY.format(enrollment_id=enrollment.pk)
    report: dict[str, int] | None = cache.get(key)

    # None means there is nothing in Redis: count in the database and save
    if report is None:
        report = {"progress": enrollment.progress, **get_lessons_statistics(enrollment)}
        cache.set(key, report, CACHE_TIMEOUT)

    return report


def get_user_stats(user_id: int) -> dict[str, int]:
    """Number of enrollments of the user by status, cached in Redis"""

    key: str = STATS_CACHE_KEY.format(user_id=user_id)
    result: dict[str, int] | None = cache.get(key)

    if result is None:
        # Group enrollments of the user by status and count them
        rows = (
            Enrollment.objects.filter(student_id=user_id, deleted_at__isnull=True)
            .values("status")
            .annotate(total=Count("id"))
        )
        # Start with zeros, so every status is always present in the response
        result = {status: 0 for status in Enrollment.Status.values}
        for row in rows:
            result[row["status"]] = row["total"]
        result["total"] = sum(result.values())
        cache.set(key, result, CACHE_TIMEOUT)

    return result


def clear_enrollment_cache(enrollment: Enrollment) -> None:
    """Delete the cached data when the enrollment changes"""

    cache.delete_many(
        [
            PROGRESS_CACHE_KEY.format(enrollment_id=enrollment.pk),
            STATS_CACHE_KEY.format(user_id=enrollment.student_id),
        ]
    )


def get_lessons_statistics(enrollment: Enrollment) -> dict[str, int]:
    """Count all lessons of the course and the lessons completed by the student"""

    # All non-deleted lessons of the course
    lessons = enrollment.course.lessons.filter(deleted_at__isnull=True)

    # Completed lessons of this enrollment
    completed: int = LessonProgress.objects.filter(
        enrollment=enrollment,
        lesson__in=lessons,
        is_completed=True,
        deleted_at__isnull=True,
    ).count()

    return {"total_lessons": lessons.count(), "completed_lessons": completed}


def recalculate_enrollment_progress(enrollment: Enrollment) -> None:
    """Recalculate the course progress in percents"""

    statistics: dict[str, int] = get_lessons_statistics(enrollment)
    total: int = statistics["total_lessons"]

    # A course without lessons has 0 percent (we must not divide by zero)
    enrollment.progress = statistics["completed_lessons"] * 100 // total if total else 0
    enrollment.save(update_fields=["progress", "updated_at"])
    clear_enrollment_cache(enrollment)


def sync_lesson_completion(lesson_progress: LessonProgress) -> None:
    """Mark the lesson as completed when all of its blocks are completed"""

    blocks = LessonBlock.objects.filter(
        lesson_id=lesson_progress.lesson_id, deleted_at__isnull=True
    )
    completed: int = lesson_progress.block_progress.filter(
        lesson_block__in=blocks, is_completed=True, deleted_at__isnull=True
    ).count()
    is_completed: bool = blocks.exists() and completed == blocks.count()

    # Save only if the value has really changed
    if is_completed != lesson_progress.is_completed:
        lesson_progress.is_completed = is_completed
        lesson_progress.completed_at = timezone.now() if is_completed else None
        lesson_progress.save(update_fields=["is_completed", "completed_at", "updated_at"])

    recalculate_enrollment_progress(lesson_progress.enrollment)
