from django.utils import timezone

from apps.enrollments.models import Enrollment, LessonProgress
from apps.lessons.models import LessonBlock


def get_lessons_statistics(enrollment: Enrollment) -> dict[str, int]:
    
    lessons = enrollment.course.lessons.filter(deleted_at__isnull=True)
    
    completed: int = LessonProgress.objects.filter(
        enrollment=enrollment,
        lesson__in=lessons,
        is_completed=True,
        deleted_at__isnull=True,
    ).count()
    
    return {"total_lessons": lessons.count(), "completed_lessons": completed}

def recalculate_enrollment_progress(enrollment: Enrollment) -> None:
    
    statistics: dict[str, int] = get_lessons_statistics(enrollment)
    total: int = statistics["total_lessons"]
    
    enrollment.progress = (
        statistics["completed_lessons"] * 100 // total if total else 0
    )
    enrollment.save(update_fields=["progress", "updated_at"])
    
def sync_lesson_completion(lesson_progress: LessonProgress) -> None:
    
    blocks = LessonBlock.objects.filter(
        lesson_id=lesson_progress.lesson_id, deleted_at__isnull=True
    )
    completed: int = lesson_progress.block_progress.filter(
        lesson_block__in=blocks, is_completed=True, deleted_at__isnull=True
    ).count()
    is_completed: bool = blocks.exists() and completed == blocks.count()
    
    if is_completed != lesson_progress.is_completed:
        lesson_progress.is_completed = is_completed
        lesson_progress.completed_at = timezone.now() if is_completed else None
        lesson_progress.save(
            update_fields=["is_completed", "completed_at", "updated_at"]
        )
        
    recalculate_enrollment_progress(lesson_progress.enrollment)