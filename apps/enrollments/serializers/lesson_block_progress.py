from typing import Any

from rest_framework.serializers import (
    ModelSerializer,
    PrimaryKeyRelatedField,
    ValidationError,
)

from apps.enrollments.models import LessonBlockProgress, LessonProgress
from apps.lessons.models import LessonBlock

class LessonBlockProgressBaseSerializer(ModelSerializer):
    
    class Meta:
        model = LessonBlockProgress
        fields = "__all__"
        
class LessonBlockProgressListSerializer(LessonBlockProgressBaseSerializer):
    
    class Meta(LessonBlockProgressBaseSerializer.Meta):
        
        fields = ["id", "lesson_block", "is_completed"]
        
class LessonBlockProgressDetailSerializer(LessonBlockProgressBaseSerializer):
    
    class Meta(LessonBlockProgressBaseSerializer.Meta):
        
        fields = [
            "id",
            "lesson_progress",
            "lesson_block",
            "is_completed",
            "created_at",
        ]
        
class LessonBlockProgressCreateSerializer(LessonBlockProgressBaseSerializer):
    
    lesson_progress = PrimaryKeyRelatedField(
        queryset=LessonProgress.objects.filter(deleted_at__isnull=True)
    )
    
    lesson_block = PrimaryKeyRelatedField(
        queryset=LessonBlock.objects.filter(deleted_at__isnull=True)
    )
    
    class Meta(LessonBlockProgressBaseSerializer.Meta):
        
        fields = ["lesson_progress", "lesson_block"]
        
    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user = self.context["request"].user
        lesson_progress: LessonProgress = attrs["lesson_progress"]
        lesson_block: LessonBlock = attrs["lesson_block"]
        
        if lesson_progress.enrollment.student_id != user.id:
            raise ValidationError(
                {"lesson_progress": ["This is not your lesson progress"]}
            )
        
        if lesson_block.lesson_id != lesson_progress.lesson_id:
            raise ValidationError(
                {"lesson_block": ["This block does not belong to the lesson"]}
            )
        
        if LessonBlockProgress.objects.filter(
            lesson_progress=lesson_progress,
            lesson_block=lesson_block,
            deleted_at__isnull=True,
        ).exists():
            raise ValidationError(
                {"lesson_block": ["Progress for this block already exists"]}
            )
        
        return super().validate(attrs)

class LessonBlockProgressUpdateSerializer(LessonBlockProgressBaseSerializer):
    
    class Meta(LessonBlockProgressBaseSerializer.Meta):
        
        fields = ["is_completed"]