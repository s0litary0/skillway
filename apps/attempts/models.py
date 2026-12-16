from django.db import models
from django.conf import settings
from apps.abstracts.models import AbstractBaseModel
from django.utils.translation import gettext_lazy as _

class TestQuestionAttempt(AbstractBaseModel):
    """A user's attempt to complete a test question block."""


    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", _("In progress")
        COMPLETED = "completed", _("Completed")


    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="test_attempts",
        verbose_name=_("User")
    )
    test_question_block = models.ForeignKey(
        "lessons.LessonBlock",
        on_delete=models.PROTECT,
        related_name="test_attempts",
        verbose_name=_("Test question block")
    )
    status=models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
        db_index=True,
        verbose_name=_("Status"),
    )


    class Meta:
        verbose_name = _("Test question attempt")
        verbose_name_plural = _("Test question attempts")
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="attempt_user_created_idx",
            ),
            models.Index(
                fields=["test_question_block", "status"],
                name="attempt_block_status_idx",
            )
        ]
    def __str__(self):
        return (
            f"Attempt {self.pk}: "
            f"{self.user} - {self.test_question_block}"
        )

class TestQuestionAttemptAnswer(AbstractBaseModel):
    """A user's selected answer to a question in an attempt."""

    test_question_attempt = models.ForeignKey(
        TestQuestionAttempt,
        on_delete=models.CASCADE,
        related_name="answers",
        verbose_name=_("Test question attempt"),
    )
    test_question = models.ForeignKey(
        "lessons.TestQuestion",
        on_delete=models.CASCADE,
        related_name="attempt_answers",
        verbose_name=_("Test question"),
    )
    selected_options = models.PositiveIntegerField(
        verbose_name=_("Selected answer ID"),
        help_text=_(
            "ID of the selected TestQuestionAnswer."
        ),
    )
    is_correct = models.BooleanField(
        default=False,
        verbose_name=_("Is correct")
    )

    class Meta:
        verbose_name = _("Test question attempt answer")
        verbose_name_plural = _("Test question attempt answers")
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["test_question_attempt", "test_question"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_active_attempt_question_answer",
            ),
        ]
        indexes = [
            models.Index(
                fields=["test_question_attempt", "test_question"],
                name="attempt_answer_question_idx",
            ),
        ]
    def __str__(self):
        return (
            f"Answer to {self.test_question} "
            f"in attempt {self.test_question_attempt_id}"
        )
