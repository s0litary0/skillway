from rest_framework.serializers import ModelSerializer

from apps.lessons.serializers.lesson_blocks import LessonBlockListSerializer
from apps.lessons.models import Lesson


class LessonBaseSerializer(ModelSerializer):
    """Base Serializer for Lesson model"""

    class Meta:
        """Meta data of the Serializer"""

        model = Lesson
        fields = "__all__"


class LessonListSerializer(LessonBaseSerializer):
    """Serializer for listing lessons"""

    class Meta(LessonBaseSerializer.Meta):
        """Meta data of the Serializer"""

        # TODO: add nested serializer for course if needed

        fields = [
            "id",
            "name",
            "description",
            "course",
            "order",
            "created_at",
            # "deleted_at",
        ]


class LessonDetailSerializer(LessonBaseSerializer):
    """Serializer for displaying Lesson instance detail without answers"""

    blocks = LessonBlockListSerializer(many=True, read_only=True)

    class Meta(LessonBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "id",
            "name",
            "description",
            "course",
            "order",
            "blocks",
            "created_at",
            # "deleted_at"
        ]

    def get_blocks(self, obj):
        """Get not softly deleted blocks"""
        blocks = obj.blocks.filter(deleted_at__isnull=True)
        return LessonBlockListSerializer(blocks, many=True).data


class LessonCreateSerializer(LessonBaseSerializer):
    """Serializer for creating Lesson instances"""

    class Meta(LessonBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "name",
            "description",
            "course",
            "order"
        ]


class LessonUpdateSerializer(LessonBaseSerializer):
    """Serializer for updating Lesson instances"""

    class Meta(LessonBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "name",
            "description",
            "order"
        ]