from typing import TYPE_CHECKING

from django.contrib import admin

from apps.enrollments.models import (
    Enrollment,
    LessonBlockProgress,
    LessonProgress,
)

# ModelAdmin[Model] works only for mypy, at runtime Django raises TypeError
if TYPE_CHECKING:
    EnrollmentAdminBase = admin.ModelAdmin[Enrollment]
    LessonProgressAdminBase = admin.ModelAdmin[LessonProgress]
    BlockProgressAdminBase = admin.ModelAdmin[LessonBlockProgress]
else:
    EnrollmentAdminBase = admin.ModelAdmin
    LessonProgressAdminBase = admin.ModelAdmin
    BlockProgressAdminBase = admin.ModelAdmin


@admin.register(Enrollment)
class EnrollmentAdmin(EnrollmentAdminBase):
    """Who joined which course."""

    list_display = [
        "id", "student", "course", "status",
        "progress", "created_at", "completed_at", "deleted_at",
    ]
    list_filter = ["status", "course"]
    search_fields = ["student__email", "course__name"]


@admin.register(LessonProgress)
class LessonProgressAdmin(LessonProgressAdminBase):
    """Progress by lesson."""

    list_display = [
        "id", "enrollment", "lesson",
        "is_completed", "created_at", "completed_at", "deleted_at",
    ]
    list_filter = ["is_completed"]
    search_fields = ["enrollment__student__email"]


@admin.register(LessonBlockProgress)
class LessonBlockProgressAdmin(BlockProgressAdminBase):
    """Progress by block."""

    list_display = ["id", "lesson_progress", "lesson_block",
                    "is_completed", "created_at", "deleted_at"]
    list_filter = ["is_completed"]
