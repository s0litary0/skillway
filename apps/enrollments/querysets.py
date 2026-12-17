"""Optimized querysets for everything the API returns.

FK goes through select_related (one JOIN), M2M and reverse relations go
through prefetch_related (one extra query), numbers are counted by the
database with annotate. So the number of queries does not grow with rows.
"""

from typing import Any

from django.db.models import Count, Prefetch, Q, QuerySet

from apps.courses.models import Category
from apps.enrollments.models import (
    Enrollment,
    LessonBlockProgress,
    LessonProgress,
)


def block_progress_queryset() -> QuerySet[Any]:
    """Block progress together with its lesson block."""

    return LessonBlockProgress.objects.filter(
        deleted_at__isnull=True,
        lesson_progress__deleted_at__isnull=True,
        lesson_progress__enrollment__deleted_at__isnull=True,
    ).select_related("lesson_progress__enrollment", "lesson_block")


def lesson_progress_queryset() -> QuerySet[Any]:
    """Lesson progress with the lesson and the block counters."""

    queryset: QuerySet[Any] = (
        LessonProgress.objects.filter(
            deleted_at__isnull=True, enrollment__deleted_at__isnull=True
        )
        .select_related("enrollment", "lesson")
        .annotate(
            total_blocks=Count(
                "lesson__blocks",
                filter=Q(lesson__blocks__deleted_at__isnull=True),
                distinct=True,
            ),
            completed_blocks=Count(
                "block_progress",
                filter=Q(
                    block_progress__is_completed=True,
                    block_progress__deleted_at__isnull=True,
                    block_progress__lesson_block__deleted_at__isnull=True,
                ),
                distinct=True,
            ),
        )
    )
    return queryset


def lesson_progress_detail_queryset() -> QuerySet[Any]:
    """Same, plus all blocks of the lesson."""

    return lesson_progress_queryset().prefetch_related(
        Prefetch(
            "block_progress",
            queryset=block_progress_queryset().order_by("lesson_block__order"),
            to_attr="active_blocks",
        )
    )


def enrollment_queryset() -> QuerySet[Any]:
    """Enrollment with course, author, categories and lesson counters."""

    queryset: QuerySet[Any] = (
        Enrollment.objects.filter(deleted_at__isnull=True)
        .select_related("student", "course__author")
        .prefetch_related(
            # M2M can't be joined, so it is one separate query
            Prefetch(
                "course__categories",
                queryset=Category.objects.filter(deleted_at__isnull=True),
                to_attr="active_categories",
            )
        )
        .annotate(
            # distinct: two joins at once would multiply the rows
            total_lessons=Count(
                "course__lessons",
                filter=Q(course__lessons__deleted_at__isnull=True),
                distinct=True,
            ),
            completed_lessons=Count(
                "lesson_progress",
                filter=Q(
                    lesson_progress__is_completed=True,
                    lesson_progress__deleted_at__isnull=True,
                    lesson_progress__lesson__deleted_at__isnull=True,
                ),
                distinct=True,
            ),
        )
    )
    return queryset


def enrollment_detail_queryset() -> QuerySet[Any]:
    """Same, plus the lessons of the student."""

    return enrollment_queryset().prefetch_related(
        Prefetch(
            "lesson_progress",
            queryset=lesson_progress_queryset().order_by("lesson__order"),
            to_attr="active_progress",
        )
    )
