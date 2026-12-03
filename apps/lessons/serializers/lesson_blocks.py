from typing import Any

from django.utils.translation import gettext
from django.db import transaction

from rest_framework.serializers import (
    ModelSerializer,
    Serializer,
    CharField,
    BooleanField,
    URLField,
    JSONField,
    SerializerMethodField,
    ValidationError,
)

from apps.lessons.serializers.test_questions import TestQuestionListSerializer
from apps.lessons.models import LessonBlock, TestQuestion, TestQuestionAnswer


def validate_unique_block_order(
    lesson_id: int | None, order: int | None, instance: LessonBlock | None = None
):
    """Check if lesson block with such order exists for lesson"""

    queryset = LessonBlock.objects.filter(
        lesson=lesson_id,
        order=order,
        deleted_at__isnull=True,
    )

    if instance:
        queryset = queryset.exclude(pk=instance.pk)

    if queryset.exists():
        raise ValidationError(detail=[
            {
                "order": gettext("This order is already used in this lesson.")
            }
        ])


def validate_payload_data(block_type: LessonBlock.Type, payload: dict[str, Any] | None) -> Any:
    """Validate lesson block payload"""

    if block_type == LessonBlock.Type.VIDEO:
        payload_serializer = VideoBlockPayloadWriteSerializer(data=payload)
        payload_serializer.is_valid(raise_exception=True)
        return payload_serializer.validated_data

    elif block_type == LessonBlock.Type.TEXT:
        payload_serializer = TextBlockPayloadWriteSerializer(data=payload)
        payload_serializer.is_valid(raise_exception=True)
        return payload_serializer.validated_data

    elif block_type == LessonBlock.Type.TEST_QUESTIONS:
        payload_serializer = TestQuestionsBlockPayloadWriteSerializer(data=payload)
        payload_serializer.is_valid(raise_exception=True)
        return payload_serializer.validated_data


# ----------------------------
# TextBlockPayload Serializers
# ----------------------------
class TextBlockPayloadWriteSerializer(Serializer):
    """Text block type payload write field serializer"""

    text = CharField(allow_null=False)


class TextBlockPayloadReadSerializer(Serializer):
    """Text block type payload read field serializer"""

    text = CharField(allow_null=False, read_only=True)


# ----------------------------
# VideoBlockPayload Serializers
# ----------------------------
class VideoBlockPayloadWriteSerializer(Serializer):
    """Video block type payload write field serializer"""

    video_url = URLField(allow_null=True)


class VideoBlockPayloadReadSerializer(Serializer):
    """Video block type payload read field serializer"""

    video_url = URLField(allow_null=True, read_only=True)


# ----------------------------
# TestQuestionBlockPayload Serializers
# ----------------------------
class TestQuestionAnswerPayloadSerializer(Serializer):
    """Payload test question serializer"""

    text = CharField(max_length=TestQuestionAnswer.ANSWER_MAX_LENGTH, required=True)
    is_correct = BooleanField(required=True)


class TestQuestionPayloadSerializer(Serializer):
    """Payload test question serializer"""

    question = CharField(max_length=TestQuestion.QUESTION_MAX_LENGTH, required=True)
    hint = CharField(required=False)
    answers = TestQuestionAnswerPayloadSerializer(many=True, allow_empty=False)

    def validate_answers(self, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Check if at least 1 answer is marked correct"""

        if not any(answer["is_correct"] for answer in value):
            raise ValidationError(
                detail=[
                    {
                        "payload": gettext("At least one answer must be marked as correct.")
                    }
                ]
            )

        return value


class TestQuestionsBlockPayloadWriteSerializer(Serializer):
    """Test Question block type payload write field serializer"""

    test_questions = TestQuestionPayloadSerializer(many=True, allow_empty=False)


class TestQuestionsBlockPayloadReadSerializer(Serializer):
    """Test Question block type payload read field serializer"""

    # reads from database models
    # test_questions = TestQuestionListSerializer(many=True, read_only=True)
    test_questions = SerializerMethodField()

    def get_test_questions(self, obj: LessonBlock) -> Any:
        """Get not softly deleted test questions"""

        questions = obj.test_questions.filter(deleted_at__isnull=True)
        return TestQuestionListSerializer(
            questions,
            many=True,
            context=self.context,
        ).data
    

class LessonBlockBaseSerializer(ModelSerializer):
    """Base Serializer for LessonBlock model"""

    payload = SerializerMethodField()

    class Meta:
        """Meta data of the Serializer"""

        model = LessonBlock
        fields = "__all__"

    def get_payload(self, obj: LessonBlock) -> Any:
        """Constract LessonBlock payload"""

        block_type = obj.type

        if block_type == LessonBlock.Type.TEXT:
            return TextBlockPayloadReadSerializer(
                obj.payload, context=self.context
            ).data
        if block_type == LessonBlock.Type.VIDEO:
            return VideoBlockPayloadReadSerializer(
                obj.payload, context=self.context
            ).data
        if block_type == LessonBlock.Type.TEST_QUESTIONS:
            return TestQuestionsBlockPayloadReadSerializer(
                obj, context=self.context
            ).data

        return obj.payload


class LessonBlockListSerializer(LessonBlockBaseSerializer):
    """Serializer for listing LessonBlocks"""

    class Meta(LessonBlockBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "id",
            "type",
            "name",
            "description",
            # "lesson",
            "order",
            "payload",
        ]


class LessonBlockDetailSerializer(LessonBlockBaseSerializer):
    """Serializer for displaying LessonBlock instance detail"""

    class Meta(LessonBlockBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "id",
            "type",
            "name",
            "description",
            # "lesson",
            "order",
            "payload",
        ]


class LessonBlockCreateSerializer(LessonBlockBaseSerializer):
    """Serializer for creating LessonBlock instances"""

    payload = JSONField(write_only=True, required=True)

    class Meta(LessonBlockBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = ["type", "name", "description", "lesson", "order", "payload"]

    # def validate_payload(self, value: dict[str, Any]) -> dict[str, Any]:
    #     """Validate lesson block payload data"""

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Validate lesson block body data"""

        lesson_id = attrs.get("lesson", None)
        order = attrs.get("order", None)

        validate_unique_block_order(lesson_id=lesson_id, order=order)

        block_type: LessonBlock.Type = attrs.get("type", LessonBlock.Type.TEXT)
        raw_payload: dict = attrs.get("payload", {})

        attrs["payload"] = validate_payload_data(
            block_type=block_type, payload=raw_payload
        )

        return attrs

    def create(self, validated_data: dict[str, Any]) -> LessonBlock:
        """Create a block of every type"""

        block_type = validated_data.get("type")
        payload = validated_data.get("payload") or {}

        if block_type == LessonBlock.Type.TEST_QUESTIONS:
            payload = validated_data.pop("payload", None)

        with transaction.atomic():
            block = LessonBlock.objects.create(**validated_data)

            if block_type == LessonBlock.Type.TEST_QUESTIONS:        
                for q_data in payload["test_questions"]:
                    question = TestQuestion.objects.create(
                        question=q_data["question"], 
                        hint=q_data.get("hint", ""), 
                        block=block
                    )
                    for a_data in q_data["answers"]:
                        TestQuestionAnswer.objects.create(
                            test_question=question,
                            text=a_data["text"],
                            is_correct=bool(a_data.get("is_correct", False)),
                        )

        return block


class LessonBlockUpdateSerializer(LessonBlockBaseSerializer):
    """Serializer for updating LessonBlock instances"""

    payload = JSONField(write_only=True, required=False)

    class Meta(LessonBlockBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = ["type", "name", "lesson", "description", "order", "payload"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Validate lesson block body data"""

        lesson = attrs.get("lesson") or (
            self.instance.lesson_id if self.instance else None
        )
        if not lesson:
            raise ValidationError(
                detail=[
                    {
                        "lesson": gettext("Updating lesson block requires lesson ID.")
                    }
                ]
            )

    
        if "order" in attrs:
            order = attrs.get("order")
            validate_unique_block_order(
                lesson_id=lesson, order=order, instance=self.instance
            )

        if "payload" in attrs:
            raw_payload = attrs.get("payload", None)
            block_type = attrs.get(
                "type", self.instance.type if self.instance else LessonBlock.Type.TEXT
            )
            validate_payload_data(block_type=block_type, payload=raw_payload)

        return attrs

    def update(
        self, instance: LessonBlock, validated_data: dict[str, Any]
    ) -> LessonBlock:
        """Update a block of every type"""

        payload_data = validated_data.pop("payload", None)

        instance = super().update(instance=instance, validated_data=validated_data)

        if payload_data is not None:
            instance.payload = payload_data
            instance.save(update_fields=["payload"])

        return instance
