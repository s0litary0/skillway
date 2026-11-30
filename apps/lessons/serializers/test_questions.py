from rest_framework.serializers import ModelSerializer

from apps.lessons.models import TestQuestion, TestQuestionAnswer


class TestQuestionBaseSerializer(ModelSerializer):
    """Base Serializer for TestQuestion model"""

    class Meta:
        """Meta data of the Serializer"""

        model = TestQuestion
        fields = "__all__"


class TestQuestionListSerializer(TestQuestionBaseSerializer):
    """Serializer for listing TestQuestions"""

    class Meta(TestQuestionBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "id",
            "question",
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
            "answer",
            "is_correct"
        ]


class TestQuestionAnswerDetailSerializer(TestQuestionAnswerBaseSerializer):
    """Serializer for displaying TestQuestionAnswer instance detail"""

    class Meta(TestQuestionAnswerBaseSerializer.Meta):
            """Meta data of the Serializer"""
    
            fields = [
                "id",
                "answer",
                "is_correct",
                "test_question"
            ]


class TestQuestionAnswerCreateSerializer(TestQuestionAnswerBaseSerializer):
    """Serializer for creating TestQuestionAnswer instances"""

    class Meta(TestQuestionAnswerBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "answer",
            "is_correct",
            "test_question"
        ]


class TestQuestionAnswerUpdateSerializer(TestQuestionAnswerBaseSerializer):
    """Serializer for updating TestQuestionAnswer instances"""

    class Meta(TestQuestionAnswerBaseSerializer.Meta):
        """Meta data of the Serializer"""

        fields = [
            "answer",
            "is_correct"
        ]