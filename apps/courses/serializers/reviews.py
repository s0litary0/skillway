from typing import Any

from django.utils.translation import gettext_lazy as _

from rest_framework.serializers import (
    ModelSerializer,
    Serializer,
    IntegerField,
    PrimaryKeyRelatedField,
    ValidationError,
)

from apps.courses.serializers.authors import CourseAuthorSerializer
from apps.courses.models import Course, Review
from apps.enrollments.models import Enrollment


class ReviewBaseSerializer(ModelSerializer):
    """for review model"""

    class Meta:

        model = Review
        fields = "__all__"
        extra_kwargs = {"rating": {"min_value": 1, "max_value": 5}}


class ReviewListFiltersSerializer(Serializer):
    """for review list filters"""

    course = IntegerField(required=False, min_value=1)
    rating = IntegerField(required=False, min_value=1, max_value=5)


class ReviewListSerializer(ReviewBaseSerializer):
    """for listing reviews"""

    author = CourseAuthorSerializer(read_only=True)

    class Meta(ReviewBaseSerializer.Meta):
        fields = ["id", "author", "rating", "comment", "created_at"]


class ReviewDetailSerializer(ReviewBaseSerializer):
    """for displaying review instance detail"""

    author = CourseAuthorSerializer(read_only=True)

    class Meta(ReviewBaseSerializer.Meta):
        fields = ["id", "course", "author", "rating", "comment", "created_at"]


class ReviewCreateSerializer(ReviewBaseSerializer):
    """for creating review instances"""

    course = PrimaryKeyRelatedField(
        queryset=Course.objects.filter(deleted_at__isnull=True)
    )

    class Meta(ReviewBaseSerializer.Meta):
        fields = ["course", "rating", "comment"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Only students of the course, one review per student"""

        user = self.context["request"].user
        course: Course = attrs["course"]

        if course.author_id == user.id:
            raise ValidationError(
                {"course": [_("You can't review your own course.")]}
            )

        is_student: bool = (
            Enrollment.objects.filter(
                student=user,
                course=course,
                deleted_at__isnull=True,
            )
            .exclude(status=Enrollment.Status.DROPPED)
            .exists()
        )
        if not is_student:
            raise ValidationError(
                {
                    "course": [
                        _(
                            "Only the students of the course "
                            "can leave a review."
                        )
                    ]
                }
            )

        if Review.objects.filter(
            author=user, course=course, deleted_at__isnull=True
        ).exists():
            raise ValidationError(
                {"course": [_("You have already reviewed this course.")]}
            )

        return super().validate(attrs)


class ReviewUpdateSerializer(ReviewBaseSerializer):
    """for updated review instances (course cant be changed)"""

    class Meta(ReviewBaseSerializer.Meta):
        fields = ["rating", "comment"]
