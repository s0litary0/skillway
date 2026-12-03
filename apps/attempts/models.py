from django.db import models
from django.conf import settings
from apps.abstracts.models import AbstractBaseModel
from django.utils.translation import gettext_lazy as _

class TestQuestionAttempt(AbstractBaseModel):
    """Model of the questions block attempt by the user"""
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", _("In progress")
        COMPLETED = "completed", _("Completed")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="test_attempts",
    )
    test_question_block = models.ForeignKey(
        "lessons.LessonBlock",
        on_delete=models.CASCADE,
        related_name="test_attempts",
    )
    status=models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
    )
    def __str__(self):
        return f"Test attempt of the user {self.user.email} in block {self.test_question_block}"

class TestQuestionAttemptAnswer(AbstractBaseModel):
    """Model of the response to certain one question in the attempt"""
    test_question_attempt = models.ForeignKey(
        TestQuestionAttempt,
        on_delete=models.CASCADE,
        related_name="answers"
    )
    test_question = models.ForeignKey(
        "lessons.TestQuestion",
        on_delete=models.CASCADE,
        related_name="attempt_answers"
    )
    selected_options = models.IntegerField()
    is_correct = models.BooleanField(
        default=False
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["test_question_attempt", "test_question"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_active_attempt_question_answer",
            ),
        ]
    def __str__(self):
        return f"Response to the question '{self.test_question}' from the user {self.test_question_attempt.user.email}"
