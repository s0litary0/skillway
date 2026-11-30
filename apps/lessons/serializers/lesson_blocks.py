from typing import Any

from rest_framework.serializers import (
    ModelSerializer,
    Serializer,
    CharField,
    URLField,
    SerializerMethodField
)

from apps.lessons.serializers.test_questions import TestQuestionListSerializer
from apps.lessons.models import LessonBlock


class TextBlockPayloadSerializer(Serializer):
    """Text block type payload field serializer"""

    text = CharField(allow_null=False)


class VideoBlockPayloadSerializer(Serializer):
    """Video block type payload field serializer"""

    video_url = URLField()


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
            questions = obj.test_questions.all()
            return {
                "questions": TestQuestionListSerializer(questions, many=True).data
            }  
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
            "payload"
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
            "payload"
        ]


class LessonBlockCreateSerializer(LessonBlockBaseSerializer):
    """Serializer for creating LessonBlock instances"""

    class Meta(LessonBlockBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "type",
            "name",
            "description",
            "lesson",
            "order",
            "payload"
        ]


class LessonBlockUpdateSerializer(LessonBlockBaseSerializer):
    """Serializer for updating LessonBlock instances"""

    class Meta(LessonBlockBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "type",
            "name",
            "description",
            "order",
            "payload"
        ]