from typing import Any

from django.utils.translation import gettext_lazy as _

from rest_framework.serializers import (
    ModelSerializer,
    Serializer,
    CharField,
    DictField,
    ChoiceField, 
    FloatField,
    IntegerField,
    PrimaryKeyRelatedField,
    ValidationError,
)

from apps.courses.serializers.authors import CourseAuthorSerializer
from apps.courses.models import Category, Course
from apps.courses.serializers.categories import CategoryListSerializer


class CourseBaseSerializer(ModelSerializer):
    """Base serializer for course model"""

    class Meta:

        model = Course
        fields = "__all__"


class CourseListFiltersSerializer(Serializer):
    """for course list filters"""

    ORDERING_CHOICES = ("newest", "oldest", "popular", "rating")

    search = CharField(required=False, allow_blank=True)
    category = IntegerField(required=False, min_value=1)
    author = IntegerField(required=False, min_value=1)
    ordering = ChoiceField(choices=ORDERING_CHOICES, default="newest")


class CourseListSerializer(CourseBaseSerializer):
    """for listing courses"""

    author = CourseAuthorSerializer(read_only=True)
    categories = CategoryListSerializer(many=True, read_only=True)
    students_count = IntegerField(read_only=True)
    reviews_count = IntegerField(read_only=True)
    avg_rating = FloatField(read_only=True)

    class Meta(CourseBaseSerializer.Meta):
        fields = [
            "id",
            "name",
            "image",
            "author",
            "categories",
            "students_count",
            "reviews_count",
            "avg_rating",
            "created_at",
        ]


class CourseDetailSerializer(CourseBaseSerializer):
    """for displaying course instance detail"""

    author = CourseAuthorSerializer(read_only=True)
    categories = CategoryListSerializer(many=True, read_only=True)
    students_count = IntegerField(read_only=True)
    reviews_count = IntegerField(read_only=True)
    avg_rating = FloatField(read_only=True)

    class Meta(CourseBaseSerializer.Meta):
        fields = [
            "id",
            "name",
            "description",
            "image",
            "author",
            "categories",
            "students_count",
            "reviews_count",
            "avg_rating",
            "created_at",
        ]


class CourseCreateSerializer(CourseBaseSerializer):
    """for creating course instances"""

    categories = PrimaryKeyRelatedField(
        many=True,
        queryset=Category.objects.filter(deleted_at__isnull=True),
    )

    class Meta(CourseBaseSerializer.Meta):
        fields = ["name", "description", "image", "categories"]

    def validate_categories(self, value: list[Category]) -> list[Category]:
        """course must have at least 1 category"""

        if not value:
            raise ValidationError(_("Choose at least one category."))
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """The author can't have two courses with the same name"""

        name: str | None = attrs.get("name")
        if name:
            courses = Course.objects.filter(
                author=self.context["request"].user,
                name__iexact=name.strip(),
                deleted_at__isnull=True,
            )
            if self.instance:
                courses = courses.exclude(pk=self.instance.pk)

            if courses.exists():
                raise ValidationError(
                    {"name": [_("You already have a course with this name.")]}
                )
        return super().validate(attrs)


class CourseUpdateSerializer(CourseCreateSerializer):
    """for upd course instances"""

    class Meta(CourseBaseSerializer.Meta):
        fields = ["name", "description", "image", "categories"]


class EnrollmentsStatsSerializer(Serializer):
    """for the enrollments numbers inside the course stats"""

    active = IntegerField()
    completed = IntegerField()
    dropped = IntegerField()


class CourseStatsSerializer(Serializer):
    """for course statistics (only for the author and staff)"""

    course_id = IntegerField()
    students_count = IntegerField()
    enrollments = EnrollmentsStatsSerializer()
    completion_rate = FloatField()
    avg_progress = FloatField()
    reviews_count = IntegerField()
    avg_rating = FloatField(allow_null=True)
    rating_distribution = DictField(child=IntegerField())