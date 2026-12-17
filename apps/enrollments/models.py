from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.abstracts.models import AbstractBaseModel

MAX_PROGRESS = 100


class Enrollment(AbstractBaseModel):
    """Student joined a course."""

    STATUS_MAX_LENGTH = 20

    class Status(models.TextChoices):
        ACTIVE = "active", _("Active")
        COMPLETED = "completed", _("Completed")
        DROPPED = "dropped", _("Dropped")

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name=_("Student"),
        help_text=_("User who joined the course"),
    )
    course = models.ForeignKey(
        "courses.Course",
        on_delete=models.CASCADE,
        related_name="enrollments",
        verbose_name=_("Course"),
    )
    status = models.CharField(
        max_length=STATUS_MAX_LENGTH,
        choices=Status.choices,
        default=Status.ACTIVE,
        verbose_name=_("Status"),
    )
    progress = models.PositiveSmallIntegerField(
        default=0,
        validators=[MaxValueValidator(MAX_PROGRESS)],
        verbose_name=_("Progress"),
        help_text=_("Percent of finished lessons, from 0 to 100"),
    )
    completed_at = models.DateTimeField(
        blank=True, null=True, verbose_name=_("Completed at")
    )
    updated_at = models.DateTimeField(
        auto_now=True, verbose_name=_("Updated at")
    )

    class Meta:
        db_table = "enrollments"
        verbose_name = _("Enrollment")
        verbose_name_plural = _("Enrollments")
        ordering = ("-created_at",)
        get_latest_by = "created_at"
        indexes = [
            models.Index(
                fields=("student", "status"),
                name="enrollment_student_status_idx",
            ),
            models.Index(
                fields=("course", "status"),
                name="enrollment_course_status_idx",
            ),
        ]
        constraints = [
            # student can't join the same course twice
            models.UniqueConstraint(
                fields=["student", "course"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_student_course",
            ),
            models.CheckConstraint(
                condition=models.Q(progress__lte=MAX_PROGRESS),
                name="enrollment_progress_lte_100",
                violation_error_message=_("Progress can't be more than 100."),
            ),
            # completed_at is filled only for a completed enrollment
            models.CheckConstraint(
                condition=(
                    models.Q(status="completed", completed_at__isnull=False)
                    | (
                        ~models.Q(status="completed")
                        & models.Q(completed_at__isnull=True)
                    )
                ),
                name="enrollment_completed_at_matches_status",
                violation_error_message=_(
                    "Completion date must be set only for a completed "
                    "enrollment."
                ),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.student} / {self.course}"


class LessonProgress(AbstractBaseModel):
    """How far the student got in a lesson."""

    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        related_name="lesson_progress",
        verbose_name=_("Enrollment"),
    )
    lesson = models.ForeignKey(
        "lessons.Lesson",
        on_delete=models.CASCADE,
        related_name="progress",
        verbose_name=_("Lesson"),
    )
    is_completed = models.BooleanField(
        default=False, verbose_name=_("Is completed")
    )
    completed_at = models.DateTimeField(
        blank=True, null=True, verbose_name=_("Completed at")
    )
    updated_at = models.DateTimeField(
        auto_now=True, verbose_name=_("Updated at")
    )

    class Meta:
        db_table = "lesson_progress"
        verbose_name = _("Lesson progress")
        verbose_name_plural = _("Lesson progress")
        ordering = ("-created_at",)
        get_latest_by = "created_at"
        indexes = [
            models.Index(
                fields=("enrollment", "is_completed"),
                name="lesson_progress_enr_done_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "lesson"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_enrollment_lesson",
            ),
            # a finished lesson has a date, an unfinished one does not
            models.CheckConstraint(
                condition=(
                    models.Q(is_completed=True, completed_at__isnull=False)
                    | models.Q(is_completed=False, completed_at__isnull=True)
                ),
                name="lesson_progress_completed_at_matches",
                violation_error_message=_(
                    "Completion date must be set only for a completed "
                    "lesson."
                ),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.enrollment} / {self.lesson}"


class LessonBlockProgress(AbstractBaseModel):
    """Same thing but for one block of a lesson."""

    lesson_progress = models.ForeignKey(
        LessonProgress,
        on_delete=models.CASCADE,
        related_name="block_progress",
        verbose_name=_("Lesson progress"),
    )
    lesson_block = models.ForeignKey(
        "lessons.LessonBlock",
        on_delete=models.CASCADE,
        related_name="progress",
        verbose_name=_("Lesson block"),
    )
    is_completed = models.BooleanField(
        default=False, verbose_name=_("Is completed")
    )

    class Meta:
        db_table = "lesson_block_progress"
        verbose_name = _("Block progress")
        verbose_name_plural = _("Block progress")
        ordering = ("-created_at",)
        get_latest_by = "created_at"
        indexes = [
            models.Index(
                fields=("lesson_progress", "is_completed"),
                name="block_progress_lp_done_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["lesson_progress", "lesson_block"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_lesson_progress_block",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.lesson_progress} / {self.lesson_block}"
