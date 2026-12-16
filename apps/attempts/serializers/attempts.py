from django.utils.translation import gettext_lazy as _

from rest_framework.serializers import (
    CharField, ChoiceField, IntegerField, ModelSerializer,
    Serializer, ValidationError,
)

from apps.attempts.models import TestQuestionAttempt
from apps.attempts.services.attempt_service import create_attempt


class TestQuestionAttemptBaseSerializer(ModelSerializer):
    status_display = CharField(source="get_status_display", read_only=True)

    class Meta:
        model = TestQuestionAttempt
        fields = "__all__"
        read_only_fields = (
            "id",
            "user",
            "status",
            "created_at",
            "deleted_at",
        )


class TestQuestionAttemptListSerializer(TestQuestionAttemptBaseSerializer):
    class Meta(TestQuestionAttemptBaseSerializer.Meta):
        fields = (
            "id",
            "test_question_block",
            "status",
            "status_display",
            "created_at",
        )


class TestQuestionAttemptDetailSerializer(TestQuestionAttemptBaseSerializer):
    class Meta(TestQuestionAttemptBaseSerializer.Meta):
        fields = (
            "id",
            "user",
            "test_question_block",
            "status",
            "status_display",
            "created_at"
        )


class TestQuestionAttemptCreateSerializer(TestQuestionAttemptBaseSerializer):
    test_question_block = IntegerField(min_value=1, write_only=True)

    class Meta(TestQuestionAttemptBaseSerializer.Meta):
        fields = ("test_question_block",)

    def create(self, validated_data):
        try:
            return create_attempt(
                self.context["request"].user,
                validated_data["test_question_block"],
            )
        except ValueError as error:
            raise ValidationError({"test_question_block": [str(error)]})


class TestQuestionAttemptUpdateSerializer(TestQuestionAttemptBaseSerializer):
    """The only allowed change: in_progress -> completed."""

    status = ChoiceField(
        choices=[TestQuestionAttempt.Status.COMPLETED],
        required=True,
    )

    class Meta(TestQuestionAttemptBaseSerializer.Meta):
        fields = ("status",)

    def update(self, instance, validated_data):
        raise ValidationError(
            {
                "status": [
                    _(
                        "Use the finish endpoint to complete an attempt."
                    )
                ]
            }
        )


class AttemptListFiltersSerializer(Serializer):
    status = ChoiceField(choices=TestQuestionAttempt.Status.choices, required=False)
    test_question_block = IntegerField(
        min_value=1,
        required=False,
    )