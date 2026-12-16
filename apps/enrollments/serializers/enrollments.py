from typing import Any, ClassVar, cast

from django.utils.translation import gettext_lazy as _

from rest_framework.serializers import (
    ModelSerializer,
    Serializer,
    ChoiceField,
    IntegerField,
    PrimaryKeyRelatedField,
    ValidationError,
)

from apps.courses.models import Category, Course
from apps.courses.serializers.authors import CourseAuthorSerializer
from apps.enrollments.models import Enrollment
from apps.enrollments.serializers.lesson_progress import (
    LessonProgressListSerializer,
)


class CourseCategorySerializer(ModelSerializer[Category]):
    """One category of the course."""

    class Meta:
        model = Category
        fields = ["id", "name"]


class EnrollmentCourseSerializer(ModelSerializer[Course]):
    """Course with its author (FK) and categories (M2M)."""

    author = CourseAuthorSerializer(read_only=True)
    categories = CourseCategorySerializer(
        source="active_categories", many=True, read_only=True
    )

    class Meta:
        model = Course
        fields = ["id", "name", "image", "author", "categories"]


class EnrollmentBaseSerializer(ModelSerializer[Enrollment]):
    """Common model, every child picks its own fields."""

    class Meta:
        model = Enrollment


class EnrollmentListFiltersSerializer(Serializer[Any]):
    """Checks ?status= and ?course= in the url."""

    status = ChoiceField(choices=Enrollment.Status.choices, required=False)
    course = IntegerField(required=False, min_value=1)


class EnrollmentListSerializer(EnrollmentBaseSerializer):
    """For the list, only main fields."""

    course = EnrollmentCourseSerializer(read_only=True)
    # counted by the database, see querysets.py
    total_lessons = IntegerField(read_only=True)
    completed_lessons = IntegerField(read_only=True)

    class Meta(EnrollmentBaseSerializer.Meta):
        fields = [
            "id",
            "course",
            "status",
            "progress",
            "total_lessons",
            "completed_lessons",
            "created_at",
        ]


class EnrollmentDetailSerializer(EnrollmentListSerializer):
    """For one enrollment, with lessons."""

    student = CourseAuthorSerializer(read_only=True)
    lesson_progress = LessonProgressListSerializer(
        source="active_progress", many=True, read_only=True
    )

    class Meta(EnrollmentBaseSerializer.Meta):
        fields = [
            "id",
            "student",
            "course",
            "status",
            "progress",
            "total_lessons",
            "completed_lessons",
            "lesson_progress",
            "created_at",
            "updated_at",
            "completed_at",
        ]


class EnrollmentCreateSerializer(EnrollmentBaseSerializer):
    """To join a course you only send its id."""

    course = PrimaryKeyRelatedField(
        queryset=Course.objects.filter(deleted_at__isnull=True)
    )

    class Meta(EnrollmentBaseSerializer.Meta):
        fields = ["course"]

    def validate_course(self, value: Course) -> Course:
        """Can't join your own course or join twice."""

        user = self.context["request"].user

        if value.author_id == user.id:
            raise ValidationError(_("You can't enroll in your own course."))

        if Enrollment.objects.filter(
            student=user, course=value, deleted_at__isnull=True
        ).exists():
            raise ValidationError(
                _("You are already enrolled in this course.")
            )

        return value

    def create(self, validated_data: dict[str, Any]) -> Enrollment:
        """The student is always the one who sends the request."""

        validated_data["student"] = self.context["request"].user
        enrollment: Enrollment = super().create(validated_data)
        return enrollment


class EnrollmentUpdateSerializer(EnrollmentBaseSerializer):
    """Only status can be changed."""

    # you can't set "completed" by hand, use the complete action
    ALLOWED_TRANSITIONS: ClassVar[dict[str, set[str]]] = {
        Enrollment.Status.ACTIVE: {Enrollment.Status.DROPPED},
        Enrollment.Status.DROPPED: {Enrollment.Status.ACTIVE},
        Enrollment.Status.COMPLETED: set(),
    }

    class Meta(EnrollmentBaseSerializer.Meta):
        fields = ["status"]

    def validate_status(self, value: str) -> str:
        """Check that this status change is allowed."""

        # used only for updates, so the instance is always there
        current: str = cast(Enrollment, self.instance).status

        if value != current and value not in self.ALLOWED_TRANSITIONS[current]:
            raise ValidationError(
                _("Can't change status from '%(current)s' to '%(value)s'.")
                % {
                    "current": Enrollment.Status(current).label,
                    "value": Enrollment.Status(value).label,
                }
            )
        return value
