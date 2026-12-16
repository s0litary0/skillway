from typing import Any, cast

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from rest_framework.serializers import (
    BooleanField,
    IntegerField,
    ModelSerializer,
    PrimaryKeyRelatedField,
    Serializer,
    SerializerMethodField,
    ValidationError,
)
from rest_framework.utils.serializer_helpers import ReturnList

from apps.enrollments.models import Enrollment, LessonProgress
from apps.enrollments.serializers.lesson_block_progress import (
    LessonBlockProgressListSerializer,
)
from apps.lessons.models import Lesson


class LessonProgressBaseSerializer(ModelSerializer[LessonProgress]):
    """Common model, every child picks its own fields."""

    class Meta:
        model = LessonProgress


class LessonProgressListFiltersSerializer(Serializer[Any]):
    """Checks ?enrollment=, ?lesson= and ?is_completed= in the url."""

    enrollment = IntegerField(required=False, min_value=1)
    lesson = IntegerField(required=False, min_value=1)
    # without default=None a missing parameter would mean False
    is_completed = BooleanField(
        required=False, allow_null=True, default=None
    )


class LessonProgressListSerializer(LessonProgressBaseSerializer):
    """Short version for lists."""

    class Meta(LessonProgressBaseSerializer.Meta):
        fields = ["id", "lesson", "is_completed", "completed_at"]


class LessonProgressDetailSerializer(LessonProgressBaseSerializer):
    """One lesson with all its blocks."""

    block_progress = SerializerMethodField()

    class Meta(LessonProgressBaseSerializer.Meta):
        fields = [
            "id",
            "enrollment",
            "lesson",
            "is_completed",
            "block_progress",
            "created_at",
            "completed_at",
        ]

    def get_block_progress(self, obj: LessonProgress) -> ReturnList[Any]:
        """Don't show deleted blocks."""

        blocks = obj.block_progress.filter(
            deleted_at__isnull=True
        ).order_by("lesson_block__order")
        serializer = LessonBlockProgressListSerializer(blocks, many=True)
        return cast("ReturnList[Any]", serializer.data)


class LessonProgressCreateSerializer(LessonProgressBaseSerializer):
    """Used when student starts a lesson."""

    enrollment = PrimaryKeyRelatedField(
        queryset=Enrollment.objects.filter(deleted_at__isnull=True)
    )

    lesson = PrimaryKeyRelatedField(
        queryset=Lesson.objects.filter(deleted_at__isnull=True)
    )

    class Meta(LessonProgressBaseSerializer.Meta):
        fields = ["enrollment", "lesson"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """A few checks before we create it."""

        user = self.context["request"].user
        enrollment: Enrollment = attrs["enrollment"]
        lesson: Lesson = attrs["lesson"]

        if enrollment.student_id != user.id:
            raise ValidationError(
                {"enrollment": [_("This is not your enrollment.")]}
            )

        if enrollment.status != Enrollment.Status.ACTIVE:
            raise ValidationError(
                {"enrollment": [_("Enrollment is not active.")]}
            )

        if lesson.course_id != enrollment.course_id:
            raise ValidationError(
                {"lesson": [_("This lesson is not from your course.")]}
            )

        if LessonProgress.objects.filter(
            enrollment=enrollment,
            lesson=lesson,
            deleted_at__isnull=True,
        ).exists():
            raise ValidationError(
                {"lesson": [_("Progress for this lesson already exists.")]}
            )

        return attrs


class LessonProgressUpdateSerializer(LessonProgressBaseSerializer):
    """Only the checkbox can be changed."""

    class Meta(LessonProgressBaseSerializer.Meta):
        fields = ["is_completed"]

    def update(
        self, instance: LessonProgress, validated_data: dict[str, Any]
    ) -> LessonProgress:
        """Set the date when completed, remove it when unchecked."""

        is_completed = validated_data.get("is_completed")

        if is_completed is True and not instance.is_completed:
            validated_data["completed_at"] = timezone.now()
        elif is_completed is False:
            validated_data["completed_at"] = None

        updated: LessonProgress = super().update(instance, validated_data)
        return updated
