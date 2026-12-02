from rest_framework.serializers import ModelSerializer

from apps.lessons.models import TestQuestion, TestQuestionAnswer


# --------------------------
# TestQuestionAnswer
# --------------------------
class TestQuestionAnswerBaseSerializer(ModelSerializer):
    """Base Serializer for TestQuestionAnswer model"""

    class Meta:
        """Meta data of the Serializer"""

        model = TestQuestionAnswer
        fields = "__all__"


class TestQuestionAnswerListSerializer(TestQuestionAnswerBaseSerializer):
    """Serializer for listing TestQuestionAnswer"""

    class Meta(TestQuestionAnswerBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "id",
            "text",
            # "is_correct"
        ]


class TestQuestionAnswerDetailSerializer(TestQuestionAnswerBaseSerializer):
    """Serializer for displaying TestQuestionAnswer instance detail"""

    class Meta(TestQuestionAnswerBaseSerializer.Meta):
            """Meta data of the Serializer"""
    
            fields = [
                "id",
                "text",
                "is_correct",
                "test_question"
            ]


class TestQuestionAnswerCreateSerializer(TestQuestionAnswerBaseSerializer):
    """Serializer for creating TestQuestionAnswer instances"""

    class Meta(TestQuestionAnswerBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "text",
            "is_correct",
            "test_question"
        ]


class TestQuestionAnswerUpdateSerializer(TestQuestionAnswerBaseSerializer):
    """Serializer for updating TestQuestionAnswer instances"""

    class Meta(TestQuestionAnswerBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "text",
            "is_correct"
        ]


# --------------------------
# TestQuestion
# --------------------------
class TestQuestionBaseSerializer(ModelSerializer):
    """Base Serializer for TestQuestion model"""

    class Meta:
        """Meta data of the Serializer"""

        model = TestQuestion
        fields = "__all__"


class TestQuestionListSerializer(TestQuestionBaseSerializer):
    """Serializer for listing TestQuestions"""

    answers = TestQuestionAnswerListSerializer(many=True, read_only=True)

    class Meta(TestQuestionBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "id",
            "question",
            "answers"
        ]


class TestQuestionDetailSerializer(TestQuestionBaseSerializer):
    """Serializer for displaying TestQuestion instance detail"""

    class Meta(TestQuestionBaseSerializer.Meta):
            """Meta data of the Serializer"""
    
            fields = [
                "id",
                "question",
                "hint"
            ]


class TestQuestionCreateSerializer(TestQuestionBaseSerializer):
    """Serializer for creating TestQuestion instances"""

    class Meta(TestQuestionBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "question",
            "hint"
        ]


class TestQuestionUpdateSerializer(TestQuestionBaseSerializer):
    """Serializer for updating TestQuestion instances"""

    class Meta(TestQuestionBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "question",
            "hint"
        ]
