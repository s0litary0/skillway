from django.utils.translation import gettext_lazy as _
from rest_framework.serializers import (
    IntegerField, ModelSerializer, SerializerMethodField, ValidationError,
)

from apps.attempts.models import TestQuestionAttempt, TestQuestionAttemptAnswer
from apps.attempts.services.answer_service import submit_answer, update_answer


class TestQuestionAttemptAnswerBaseSerializer(ModelSerializer):
    is_correct = SerializerMethodField()

    class Meta:
        model = TestQuestionAttemptAnswer
        fields = "__all__"

    def get_is_correct(self, obj):
        if obj.test_question_attempt.status != TestQuestionAttempt.Status.COMPLETED:
            return None
        return obj.is_correct


class TestQuestionAttemptAnswerListSerializer(TestQuestionAttemptAnswerBaseSerializer):
    class Meta(TestQuestionAttemptAnswerBaseSerializer.Meta):
        fields = ["id", "test_question", "selected_options", "is_correct"]


class TestQuestionAttemptAnswerDetailSerializer(TestQuestionAttemptAnswerBaseSerializer):
    class Meta(TestQuestionAttemptAnswerBaseSerializer.Meta):
        fields = ["id", "test_question_attempt", "test_question",
                  "selected_options", "is_correct", "created_at"]


class TestQuestionAttemptAnswerCreateSerializer(TestQuestionAttemptAnswerBaseSerializer):
    test_question_attempt = IntegerField(min_value=1, write_only=True)
    test_question = IntegerField(min_value=1, write_only=True)
    selected_options = IntegerField(min_value=1, write_only=True)

    class Meta(TestQuestionAttemptAnswerBaseSerializer.Meta):
        fields = ["test_question_attempt", "test_question", "selected_options"]
        validators = []

    def create(self, validated_data):
        try:
            return submit_answer(
                self.context["request"].user,
                validated_data["test_question_attempt"],
                validated_data["test_question"],
                validated_data["selected_options"],
            )
        except ValueError as error:
            raise ValidationError({"details": [str(error)]})


class TestQuestionAttemptAnswerUpdateSerializer(TestQuestionAttemptAnswerBaseSerializer):
    selected_options = IntegerField(min_value=1)

    class Meta(TestQuestionAttemptAnswerBaseSerializer.Meta):
        fields = ["selected_options"]
        validators = []

    def validate(self, attrs):
        if "selected_options" not in attrs:
            raise ValidationError({"selected_options": [_("This field is required.")]})
        return attrs

    def update(self, instance, validated_data):
        try:
            return update_answer(
                self.context["request"].user, instance,
                validated_data["selected_options"],
            )
        except ValueError as error:
            raise ValidationError({"details": [str(error)]})
