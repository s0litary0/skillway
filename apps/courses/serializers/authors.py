from rest_framework.serializers import ModelSerializer

from django.contrib.auth import get_user_model


class CourseAuthorSerializer(ModelSerializer):
    """Short info about the author of the course/review"""

    class Meta:
        """Meta data of the Serializer"""

        model = get_user_model()
        fields = ["id", "first_name", "last_name", "avatar"]
