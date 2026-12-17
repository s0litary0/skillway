from typing import Any

from django.utils.translation import gettext_lazy as _

from rest_framework.serializers import (
    BooleanField,
    ChoiceField,
    IntegerField,
    ModelSerializer,
    PrimaryKeyRelatedField,
    Serializer,
    ValidationError,
)

from apps.enrollments.models import LessonBlockProgress, LessonProgress
from apps.lessons.models import LessonBlock


class LessonBlockShortSerializer(ModelSerializer[LessonBlock]):
    """Which block it is, without the heavy payload."""

    class Meta:
        model = LessonBlock
        fields = ["id", "name", "type", "order"]


class LessonBlockProgressBaseSerializer(
    ModelSerializer[LessonBlockProgress]
):
    """Common model, every child picks its own fields."""

    class Meta:
        model = LessonBlockProgress


class BlockCompletionFilterSerializer(Serializer[Any]):
    """Checks ?is_completed= in the url."""

    # without default=None a missing parameter would mean False
    is_completed = BooleanField(
        required=False, allow_null=True, default=None
    )


class LessonBlockProgressListFiltersSerializer(
    BlockCompletionFilterSerializer
):
    """All filters of the block progress list."""

    lesson_progress = IntegerField(required=False, min_value=1)
    lesson_block = IntegerField(required=False, min_value=1)
    type = ChoiceField(choices=LessonBlock.Type.choices, required=False)


class LessonBlockProgressListSerializer(LessonBlockProgressBaseSerializer):
    """Short version for lists."""

    lesson_block = LessonBlockShortSerializer(read_only=True)

    class Meta(LessonBlockProgressBaseSerializer.Meta):
        fields = ["id", "lesson_block", "is_completed"]


class LessonBlockProgressDetailSerializer(LessonBlockProgressBaseSerializer):
    """Everything about one block."""

    lesson_block = LessonBlockShortSerializer(read_only=True)

    class Meta(LessonBlockProgressBaseSerializer.Meta):
        fields = [
            "id",
            "lesson_progress",
            "lesson_block",
            "is_completed",
            "created_at",
        ]


class LessonBlockProgressCreateSerializer(LessonBlockProgressBaseSerializer):
    """Used when student starts a block."""

    lesson_progress = PrimaryKeyRelatedField(
        queryset=LessonProgress.objects.filter(
            deleted_at__isnull=True,
            enrollment__deleted_at__isnull=True,
        )
    )

    lesson_block = PrimaryKeyRelatedField(
        queryset=LessonBlock.objects.filter(deleted_at__isnull=True)
    )

    class Meta(LessonBlockProgressBaseSerializer.Meta):
        fields = ["lesson_progress", "lesson_block"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Your progress, right lesson, and no duplicates."""

        user = self.context["request"].user
        lesson_progress: LessonProgress = attrs["lesson_progress"]
        lesson_block: LessonBlock = attrs["lesson_block"]

        if lesson_progress.enrollment.student_id != user.id:
            raise ValidationError(
                {"lesson_progress": [_("This is not your lesson progress.")]}
            )

        if lesson_block.lesson_id != lesson_progress.lesson_id:
            raise ValidationError(
                {
                    "lesson_block": [
                        _("This block does not belong to the lesson.")
                    ]
                }
            )

        if LessonBlockProgress.objects.filter(
            lesson_progress=lesson_progress,
            lesson_block=lesson_block,
            deleted_at__isnull=True,
        ).exists():
            raise ValidationError(
                {
                    "lesson_block": [
                        _("Progress for this block already exists.")
                    ]
                }
            )

        return attrs


class LessonBlockProgressUpdateSerializer(LessonBlockProgressBaseSerializer):
    """Only the checkbox can be changed."""

    class Meta(LessonBlockProgressBaseSerializer.Meta):
        fields = ["is_completed"]
