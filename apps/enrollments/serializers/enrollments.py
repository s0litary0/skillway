from typing import Any

from django.utils import timezone

from rest_framework.serializers import (
    ModelSerializer,
    Serializer,
    ChoiceField,
    IntegerField,
    PrimaryKeyRelatedField,
    ValidationError,
)

from apps.courses.models import Course

from apps.courses.serializers.authors import CourseAuthorSerializer
from apps.enrollments.models import Enrollment

from apps.enrollments.serializers.lesson_progress import (
    LessonProgressListSerializer,
)


class EnrollmentCourseSerializer(ModelSerializer):
    
    class Meta:
        model = Course
        fields = ["id", "name", "image"]
        

class EnrollmentBaseSerializer(ModelSerializer):
    
    class Meta:
        model = Enrollment
        fields = "__all__"
        
class EnrollmentListFiltersSerializer(Serializer):
    status = ChoiceField(choices=Enrollment.Status.choices, required=False)
    course = IntegerField(required=False, min_value=1)
    
class EnrollmentListSerializer(EnrollmentBaseSerializer):
    
    course = EnrollmentCourseSerializer(read_only=True)
    
    class Meta(EnrollmentBaseSerializer.Meta):
        
        fields = ["id", "course", "status", "progress", "created_at"]
        
class EnrollmentDetailSerializer(EnrollmentBaseSerializer):
    
    student = CourseAuthorSerializer(read_only=True)
    course = EnrollmentCourseSerializer(read_only=True)
    
    lesson_progress = LessonProgressListSerializer(many=True, read_only=True)
    
    class Meta(EnrollmentBaseSerializer.Meta):
        
        fields = [
            "id",
            "student",
            "course",
            "status",
            "progress",
            "lesson_progress",
            "created_at",
            "updated_at",
            "completed_at",
        ]
        
class EnrollmentCreateSerializer(EnrollmentBaseSerializer):
    
    course = PrimaryKeyRelatedField(
        queryset=Course.objects.filter(deleted_at__isnull=True)
    )
    
    class Meta(EnrollmentBaseSerializer.Meta):
        
        fields = ["course"]
        
    def validate_course(self, value: Course) -> Course:
        user = self.context["request"].user
        
        if value.author_id == user.id:
            raise ValidationError("You cant enroll to your own course")
        
        if Enrollment.objects.filter(
            student=user, course=value, deleted_at__isnull=True
        ).exists():
            raise ValidationError("You are already enrolled to this course")
        
        return value
    
    def create(self, validated_data: dict[str, Any]) -> Enrollment:
        validated_data["student"] = self.context["request"].user
        return super().create(validated_data)
    

class EnrollmentUpdateSerializer(EnrollmentBaseSerializer):
    
    # Completion is possible only through the "complete" action
    ALLOWED_TRANSITIONS = {
        Enrollment.Status.ACTIVE: {Enrollment.Status.DROPPED},
        Enrollment.Status.DROPPED: {Enrollment.Status.ACTIVE},
        Enrollment.Status.COMPLETED: set(),
    }
    
    class Meta(EnrollmentBaseSerializer.Meta):
        fields = ["status"]
        
    
    def validate_status(self, value: str) -> str:
        
        current = self.instance.status
        
        if value != current and value not in self.ALLOWED_TRANSITIONS[current]:
            raise ValidationError(
                f"Cant change status from '{current}' to '{value}'"
            )
        return value
    
    def update(
        self, instance: Enrollment, validated_data: dict[str, Any]
    ) -> Enrollment:
        if validated_data.get("status") == Enrollment.Status.COMPLETED:
            validated_data["completed_at"] = timezone.now()
            validated_data["progress"] = 100
        
        return super().update(instance, validated_data)