from django.utils.translation import gettext_lazy as _
from django.db.models import (
    CharField,
    TextField,
    ForeignKey,
    PositiveIntegerField,
    BooleanField,
    JSONField,
    TextChoices,
    PROTECT,
    UniqueConstraint,
    Q,
)

from apps.abstracts.models import AbstractBaseModel
from apps.courses.models import Course


class Lesson(AbstractBaseModel):
    """Lesson model"""

    NAME_MAX_LENGTH = 100

    name = CharField(
        max_length=NAME_MAX_LENGTH, 
        verbose_name=_("Lesson title")
    )
    description = TextField(
        blank=True, 
        default="", 
        verbose_name=_("Lesson description")
    )
    course = ForeignKey(
        to=Course,
        on_delete=PROTECT,
        related_name="lessons",
        verbose_name=_("Related course"),
    )
    order = PositiveIntegerField(
        verbose_name=_("Lesson order")
    )

    class Meta:
        """Lesson model Meta"""

        # ordering = ["order"]
        # not free 

        constraints = [
            UniqueConstraint(
                fields=("course", "order"),
                condition=Q(deleted_at__isnull=True),
                name="unique_course_order",
            )
        ]
        verbose_name = _("Lesson")
        verbose_name_plural = _("Lessons")


class LessonBlock(AbstractBaseModel):
    """LessonBlock model"""

    TYPE_MAX_LENGTH = 30
    NAME_MAX_LENGTH = 100

    class Type(TextChoices):
        """Type choices for lesson block model"""

        TEXT = "text", _("Text")
        VIDEO = "video", _("Video")
        TEST_QUESTIONS = "test_questions", _("Test questions")

    type = CharField(
        max_length=TYPE_MAX_LENGTH,
        default=Type.TEXT,
        choices=Type.choices,
        verbose_name=_("Lesson block type"),
    )
    name = CharField(
        max_length=NAME_MAX_LENGTH, 
        verbose_name=_("Lesson block title")
    )
    description = TextField(
        blank=True, 
        default="", 
        verbose_name=_("Lesson block description")
    )
    lesson = ForeignKey(
        to=Lesson,
        on_delete=PROTECT,
        related_name="blocks",
        verbose_name=_("Related lesson"),
    )
    order = PositiveIntegerField(
        verbose_name=_("Lesson block order")
    )
    payload = JSONField(
        default=dict,
        blank=True,
        verbose_name=_("Lesson block payload")
    )

    class Meta:
        """LessonBlock model Meta"""

        # ordering = ["order"]
        # not free

        constraints = [
            UniqueConstraint(
                fields=("lesson", "order"),
                condition=Q(deleted_at__isnull=True),
                name="unique_lesson_order",
            )
        ]
        verbose_name = _("Lesson block")
        verbose_name_plural = _("Lesson blocks")


class TestQuestion(AbstractBaseModel):
    """TestQuestion model"""

    QUESTION_MAX_LENGTH = 200
    HINT_MAX_LENGTH = 100

    question = CharField(
        max_length=QUESTION_MAX_LENGTH, 
        verbose_name=_("Test question")
    )
    hint = CharField(
        max_length=HINT_MAX_LENGTH, 
        blank=True, 
        default="", 
        verbose_name=_("Question hint")
    )
    block = ForeignKey(
        to=LessonBlock,
        on_delete=PROTECT,
        related_name="test_questions",
        verbose_name=_("Related test question block"),
    )

    class Meta:
        """TestQuestion model Meta"""

        verbose_name = _("Test question")
        verbose_name_plural = _("Test questions")


class TestQuestionAnswer(AbstractBaseModel):
    """TestQuestionAnswer model"""

    ANSWER_MAX_LENGTH = 200

    text = CharField(
        max_length=ANSWER_MAX_LENGTH, 
        verbose_name=_("Test question answer")
    )
    is_correct = BooleanField(
        default=False, 
        blank=True, 
        verbose_name=_("Is correct answer")
    )
    test_question = ForeignKey(
        to=TestQuestion,
        on_delete=PROTECT,
        related_name="answers",
        verbose_name=_("Related test question"),
    )

    class Meta:
        """TestQuestionAnswer model Meta"""

        verbose_name = _("Test question answer")
        verbose_name_plural = _("Test question answers")


"""
Previous implementation of storing different lesson blocks in database
"""


# class TextBlock(LessonBlock):
#     """LessonBlock's TextBlock model"""

#     text = TextField(verbose_name="Text block text")

#     class Meta:
#         """TextBlock model Meta"""

#         verbose_name_plural = "Text blocks"


# def video_directory_path(instance, filename: str):
#     return f"videos/lessons/{instance.lesson.id}/{filename}"


# class VideoBlock(LessonBlock):
#     """LessonBlock's VideoBlock model"""

#     URL_MAX_LENGTH = 200

#     video = FileField(
#         upload_to=video_directory_path,
#         blank=True,
#         null=True,
#         verbose_name="Video block video file",
#         validators=[
#             FileExtensionValidator(allowed_extensions=["mp4", "avi", "mkv", "mov"])
#         ],
#     )
#     external_link = URLField(
#         blank=True,
#         default="",
#         max_length=URL_MAX_LENGTH,
#         verbose_name="External video link",
#     )

#     class Meta:
#         """VideoBlock model Meta"""

#         verbose_name_plural = "Video blocks"


# class TestQuestionBlock(LessonBlock):
#     """LessonBlock's TestQuestionBlock model"""

#     class Meta:
#         """TestQuestionBlock model Meta"""

#         verbose_name_plural = "Test question blocks"