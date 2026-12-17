from django.utils.translation import gettext_lazy as _

from rest_framework.serializers import (
    IntegerField,
    ModelSerializer,
    Serializer,
    SerializerMethodField,
    ValidationError,
)

from apps.attempts.models import (
    TestQuestionAttempt,
    TestQuestionAttemptAnswer,
)
from apps.attempts.services.answer_service import (
    submit_answer,
    update_answer,
)


class TestQuestionAttemptAnswerBaseSerializer(ModelSerializer):
    is_correct = SerializerMethodField()

    class Meta:
        model = TestQuestionAttemptAnswer
        fields = "__all__"
        read_only_fields = (
            "id",
            "is_correct",
            "created_at",
            "deleted_at",
        )

    def get_is_correct(self, obj):
        if (
            obj.test_question_attempt.status
            != TestQuestionAttempt.Status.COMPLETED
        ):
            return None

        return obj.is_correct


class TestQuestionAttemptAnswerListSerializer(
    TestQuestionAttemptAnswerBaseSerializer
):
    class Meta(TestQuestionAttemptAnswerBaseSerializer.Meta):
        fields = (
            "id",
            "test_question",
            "selected_options",
            "is_correct",
            "created_at",
        )


class TestQuestionAttemptAnswerDetailSerializer(
    TestQuestionAttemptAnswerBaseSerializer
):
    class Meta(TestQuestionAttemptAnswerBaseSerializer.Meta):
        fields = (
            "id",
            "test_question_attempt",
            "test_question",
            "selected_options",
            "is_correct",
            "created_at",
        )


class TestQuestionAttemptAnswerCreateSerializer(
    TestQuestionAttemptAnswerBaseSerializer
):
    test_question_attempt = IntegerField(
        min_value=1,
        write_only=True,
    )
    test_question = IntegerField(
        min_value=1,
        write_only=True,
    )
    selected_options = IntegerField(
        min_value=1,
        write_only=True,
    )

    class Meta(TestQuestionAttemptAnswerBaseSerializer.Meta):
        fields = (
            "test_question_attempt",
            "test_question",
            "selected_options",
        )
        validators = []

    def create(self, validated_data):
        try:
            return submit_answer(
                user=self.context["request"].user,
                attempt_id=validated_data[
                    "test_question_attempt"
                ],
                question_id=validated_data["test_question"],
                selected_answer_id=validated_data[
                    "selected_options"
                ],
            )
        except ValueError as error:
            raise ValidationError(
                {"details": [str(error)]}
            )


class TestQuestionAttemptAnswerUpdateSerializer(
    TestQuestionAttemptAnswerBaseSerializer
):
    selected_options = IntegerField(
        min_value=1,
        required=True,
    )

    class Meta(TestQuestionAttemptAnswerBaseSerializer.Meta):
        fields = ("selected_options",)
        validators = []

    def update(self, instance, validated_data):
        try:
            return update_answer(
                user=self.context["request"].user,
                answer=instance,
                selected_answer_id=validated_data[
                    "selected_options"
                ],
            )
        except ValueError as error:
            raise ValidationError(
                {"details": [str(error)]}
            )


class AnswerListFiltersSerializer(Serializer):
    test_question_attempt = IntegerField(
        min_value=1,
        required=False,
    )
    test_question = IntegerField(
        min_value=1,
        required=False,
    )