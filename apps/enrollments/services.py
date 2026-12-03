from django.core.cache import cache
from django.db.models import Count
from django.utils import timezone

from apps.enrollments.models import Enrollment, LessonProgress
from apps.lessons.models import LessonBlock


# keys for redis
PROGRESS_CACHE_KEY: str = "enrollments:progress:{enrollment_id}"
STATS_CACHE_KEY: str = "enrollments:stats:{user_id}"
CACHE_TIMEOUT: int = 60 * 5  # 5 minutes


def get_progress_report(enrollment: Enrollment) -> dict[str, int]:
    """Progress of one enrollment (with cache)."""

    key: str = PROGRESS_CACHE_KEY.format(enrollment_id=enrollment.pk)
    report: dict[str, int] | None = cache.get(key)

    # not in cache yet, so count it and save
    if report is None:
        report = {
            "progress": enrollment.progress,
            **get_lessons_statistics(enrollment),
        }
        cache.set(key, report, CACHE_TIMEOUT)

    return report


def get_user_stats(user_id: int) -> dict[str, int]:
    """How many active/completed/dropped courses the user has."""

    key: str = STATS_CACHE_KEY.format(user_id=user_id)
    result: dict[str, int] | None = cache.get(key)

    if result is None:
        # count enrollments for each status
        rows = (
            Enrollment.objects.filter(
                student_id=user_id, deleted_at__isnull=True
            )
            .values("status")
            .annotate(total=Count("id"))
        )
        # start from 0 so all statuses are in the response
        result = {status: 0 for status in Enrollment.Status.values}
        for row in rows:
            result[row["status"]] = row["total"]
        result["total"] = sum(result.values())
        cache.set(key, result, CACHE_TIMEOUT)

    return result


def clear_enrollment_cache(enrollment: Enrollment) -> None:
    """Call this after any change, or user sees old numbers."""

    cache.delete_many(
        [
            PROGRESS_CACHE_KEY.format(enrollment_id=enrollment.pk),
            STATS_CACHE_KEY.format(user_id=enrollment.student_id),
        ]
    )


def get_lessons_statistics(enrollment: Enrollment) -> dict[str, int]:
    """Count all lessons and finished lessons."""

    lessons = enrollment.course.lessons.filter(deleted_at__isnull=True)

    completed: int = LessonProgress.objects.filter(
        enrollment=enrollment,
        lesson__in=lessons,
        is_completed=True,
        deleted_at__isnull=True,
    ).count()

    return {"total_lessons": lessons.count(), "completed_lessons": completed}


def recalculate_enrollment_progress(enrollment: Enrollment) -> None:
    """Update the percent of the course."""

    statistics: dict[str, int] = get_lessons_statistics(enrollment)
    total: int = statistics["total_lessons"]

    # check total, otherwise division by zero
    enrollment.progress = (
        statistics["completed_lessons"] * 100 // total if total else 0
    )
    enrollment.save(update_fields=["progress", "updated_at"])
    clear_enrollment_cache(enrollment)


def sync_lesson_completion(lesson_progress: LessonProgress) -> None:
    """If all blocks are done, the lesson is done too."""

    blocks = LessonBlock.objects.filter(
        lesson_id=lesson_progress.lesson_id, deleted_at__isnull=True
    )
    completed: int = lesson_progress.block_progress.filter(
        lesson_block__in=blocks, is_completed=True, deleted_at__isnull=True
    ).count()
    is_completed: bool = blocks.exists() and completed == blocks.count()

    # save only if something changed
    if is_completed != lesson_progress.is_completed:
        lesson_progress.is_completed = is_completed
        lesson_progress.completed_at = timezone.now() if is_completed else None
        lesson_progress.save(
            update_fields=["is_completed", "completed_at", "updated_at"]
        )

    recalculate_enrollment_progress(lesson_progress.enrollment)
