from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.abstracts.models import AbstractBaseModel


class Enrollment(AbstractBaseModel):
    """Student joined a course."""

    class Status(models.TextChoices):
        ACTIVE = "active", _("Active")
        COMPLETED = "completed", _("Completed")
        DROPPED = "dropped", _("Dropped")

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    course = models.ForeignKey(
        "courses.Course", on_delete=models.CASCADE, related_name="enrollments")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE)
    progress = models.PositiveSmallIntegerField(
        default=0, validators=[MaxValueValidator(100)])
    completed_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # student can't join the same course twice
        constraints = [
            models.UniqueConstraint(
                fields=["student", "course"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_student_course",
            )
        ]

    def __str__(self):
        return f"{self.student} / {self.course}"


class LessonProgress(AbstractBaseModel):
    """How far the student got in a lesson."""

    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.CASCADE, related_name="lesson_progress")
    lesson = models.ForeignKey(
        "lessons.Lesson", on_delete=models.CASCADE, related_name="progress")
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "lesson progress"
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "lesson"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_enrollment_lesson",
            ),
        ]

    def __str__(self):
        return f"{self.enrollment} / {self.lesson}"


class LessonBlockProgress(AbstractBaseModel):
    """Same thing but for one block of a lesson."""

    lesson_progress = models.ForeignKey(
        LessonProgress,
        on_delete=models.CASCADE,
        related_name="block_progress",
    )
    lesson_block = models.ForeignKey(
        "lessons.LessonBlock",
        on_delete=models.CASCADE,
        related_name="progress",
    )
    is_completed = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "lesson block progress"
        constraints = [
            models.UniqueConstraint(
                fields=["lesson_progress", "lesson_block"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_lesson_progress_block",
            ),
        ]

    def __str__(self):
        return f"{self.lesson_progress} / {self.lesson_block}"
