from typing import Any

from django.db import transaction

from rest_framework.serializers import (
    ModelSerializer,
    Serializer,
    CharField,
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
        raise ValidationError({"order": "This order is already used in this lesson."})


class TextBlockPayloadSerializer(Serializer):
    """Text block type payload field serializer"""

    text = CharField(allow_null=False)


class VideoBlockPayloadSerializer(Serializer):
    """Video block type payload field serializer"""

    video_url = URLField(allow_null=True)


class TestQuestionsBlockPayloadSerializer(Serializer):
    """Video block type payload field serializer"""

    test_questions = TestQuestionListSerializer(many=True, read_only=True)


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
            return TextBlockPayloadSerializer(obj.payload).data
        if block_type == LessonBlock.Type.VIDEO:
            return VideoBlockPayloadSerializer(obj.payload).data
        if block_type == LessonBlock.Type.TEST_QUESTIONS:
            print(obj.payload)
            return TestQuestionsBlockPayloadSerializer(obj.payload).data
        return {}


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

    payload = JSONField(write_only=True)

    class Meta(LessonBlockBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = ["type", "name", "description", "lesson", "order", "payload"]

    # def validate_payload(self, value: dict[str, Any]) -> dict[str, Any]:
    #     """Validate lesson block payload data"""

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Validate lesson block body data"""

        lesson_id = attrs.get("lesson", None)
        order= attrs.get("order", None)

        validate_unique_block_order(lesson_id=lesson_id, order=order)

        block_type = attrs.get("type")
        raw_payload: dict = attrs.get("payload", {})

        if block_type == LessonBlock.Type.VIDEO:
            payload_serializer = VideoBlockPayloadSerializer(data=raw_payload)
            payload_serializer.is_valid(raise_exception=True)
            attrs["payload"] = payload_serializer.validated_data

        elif block_type == LessonBlock.Type.TEXT:
            payload_serializer = TextBlockPayloadSerializer(data=raw_payload)
            payload_serializer.is_valid(raise_exception=True)
            attrs["payload"] = payload_serializer.validated_data

        elif block_type == LessonBlock.Type.TEST_QUESTIONS:
            questions = raw_payload.get("test_questions")

            if not isinstance(questions, list) or len(questions) == 0:
                raise ValidationError(
                    {
                        "payload": "For type 'test_questions', 'payload.test_questions' must be a non-empty list."
                    }
                )

            for idx, q in enumerate(questions):
                if not isinstance(q, dict) or not q.get("question"):
                    raise ValidationError(
                        {
                            "payload": f"Question at index {idx} must include non-empty 'question'."
                        }
                    )
                answers = q.get("answers")
                if not isinstance(answers, list) or len(answers) < 2:
                    raise ValidationError(
                        {
                            "payload": f"Question at index {idx} must include at least 2 'answers'."
                        }
                    )
                if not any(
                    a.get("is_correct") is True for a in answers if isinstance(a, dict)
                ):
                    raise ValidationError(
                        {
                            "payload": f"Question at index {idx} must have at least one answer with 'is_correct': true."
                        }
                    )

        return attrs

    def create(self, validated_data: dict[str, Any]) -> LessonBlock:
        """Create a block of every type"""

        block_type = validated_data.get("type")
        payload = validated_data.get("payload", {})

        with transaction.atomic():
            block = LessonBlock.objects.create(**validated_data)

            if block_type == LessonBlock.Type.TEST_QUESTIONS:
                for q_data in payload["test_questions"]:
                    question = TestQuestion.objects.create(
                        question=q_data["question"], block=block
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

    class Meta(LessonBlockBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = ["type", "name", "description", "order", "payload"]


    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Validate lesson block body data"""
    
        lesson_id = attrs.get("lesson", None)
        order= attrs.get("order", None)

        validate_unique_block_order(lesson_id=lesson_id, order=order, instance=self.instance)

        return attrs