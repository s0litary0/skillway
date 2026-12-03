from typing import Any

from django.utils import timezone

from rest_framework.serializers import (
    ModelSerializer,
    PrimaryKeyRelatedField,
    ValidationError
)

from apps.enrollments.models import Enrollment, LessonProgress

from apps.enrollments.serializers.lesson_block_progress import (
    LessonBlockProgressListSerializer
)
from apps.lessons.models import Lesson




class LessonProgressBaseSerializer(ModelSerializer):
    
    class Meta:
        model = LessonProgress
        fields = "__all__"
        
class LessonProgressListSerializer(LessonProgressBaseSerializer):

    class Meta(LessonProgressBaseSerializer.Meta):
        fields = ["id", "lesson", "is_completed", "completed_at"]
    
class LessonProgressDetailSerializer(LessonProgressBaseSerializer):
    
    block_progress = LessonBlockProgressListSerializer(
        many=True, read_only=True
    )

    class Meta(LessonProgressBaseSerializer.Meta):
        fields = [
            "id",
            "enrollment",
            "lesson",
            "is_completed",
            "block_progress",
            "created_at",
            "completed_at"
        ]
        
class LessonProgressCreateSerializer(LessonProgressBaseSerializer):
    
    enrollment = PrimaryKeyRelatedField(
        queryset=Enrollment.objects.filter(deleted_at__isnull=True)
    )
    
    lesson = PrimaryKeyRelatedField(
        queryset=Lesson.objects.filter(deleted_at__isnull=True)
    )
    
    class Meta(LessonProgressBaseSerializer.Meta):
        fields = ["enrollment", "lesson"]
    
    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = self.context["request"].user
        enrollment: Enrollment = attrs["enrollment"]
        lesson: Lesson = attrs["lesson"]
        
        if enrollment.student_id != user.id:
            raise ValidationError(
                {"enrollment": ["This is not your enrollment"]}
            )
        
        if enrollment.status != Enrollment.Status.ACTIVE:
            raise ValidationError({"enrollment": ["Enrollment is not active"]})
        
        if lesson.course_id != enrollment.course_id:
            raise ValidationError(
                {"lesson": ["This lesson is not from your course"]}
            )
        
        if LessonProgress.objects.filter(
            enrollment=enrollment, 
            lesson=lesson,
            deleted_at__isnull=True
        ).exists():
            raise ValidationError(
                {"lesson": ["Progress for this lesson already exists"]}
            )
        
        return super().validate(attrs)
    

class LessonProgressUpdateSerializer(LessonProgressBaseSerializer):
    
    class Meta(LessonProgressBaseSerializer.Meta):
        
        fields = ["is_completed"]
        
    def update(
        self, instance: LessonProgress, validated_data: dict[str, Any]
    ) -> LessonProgress:
        
        is_completed = validated_data.get("is_completed")
        
        if is_completed is True and not instance.is_completed:
            validated_data["completed_at"] = timezone.now()
        elif is_completed is False:
            validated_data["completed_at"] = None
        
        return super().update(instance, validated_data)    