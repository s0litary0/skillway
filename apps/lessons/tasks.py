from typing import Any
from pathlib import Path
from celery import shared_task

from django.conf import settings
from django.db.models import Prefetch
from django.core.mail import send_mail
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils.translation import gettext

from apps.lessons.serializers.lesson_blocks import LessonBlockDetailSerializer
from apps.lessons.models import Lesson, LessonBlock


EXPORT_DIR = Path("lessons/exports")


def render_block(block: LessonBlock) -> str:
    """Convert lesson block to string repr"""

    block_data: dict[str, Any] = LessonBlockDetailSerializer(block).data

    rendered = f"## {block_data['name']}"
    rendered += f"\n{block_data.get('description')}"

    payload_data = block_data.get("payload") or {}

    if block.type == LessonBlock.Type.TEXT:
        rendered += f"\n{payload_data.get('text')}"
    elif block.type == LessonBlock.Type.VIDEO:
        rendered += f"\n{payload_data.get('video_url')}"
    elif block.type == LessonBlock.Type.TEST_QUESTIONS:
        test_question_block_renderd = ""

        for test_question in payload_data["test_questions"]:
            test_question_block_renderd += f"**{test_question['question']}**"

            answers_renderd = ""

            for number, answer in enumerate(test_question["answers"]):
                answers_renderd += f"{number + 1}. {answer['text']}\n"

            test_question_block_renderd += f"\n{answers_renderd}"

        rendered += f"\n{test_question_block_renderd}"

    return rendered


@shared_task(
    name="export_lesson_to_markdown",
    bind=True,
)
def export_lesson_to_markdown(self, lesson_id: int) -> dict:
    """Genereate .md file for the lesson and store it in django storage"""

    lesson = (
        Lesson.objects.select_related("course")
        .prefetch_related(
            Prefetch(
                lookup="blocks",
                queryset=LessonBlock.objects.filter(deleted_at__isnull=True).order_by(
                    "order"
                ),
            )
        )
        .get(id=lesson_id)
    )

    parts = [f"# {lesson.name}"]

    if lesson.description:
        parts.append(lesson.description)

    for block in lesson.blocks.all():
        rendered = render_block(block)
        parts.append(rendered)

    markdown = "\n".join(parts)

    filename = f"{lesson.name}-{lesson.pk}.md"
    path = str(EXPORT_DIR / filename)

    if default_storage.exists(path):
        default_storage.delete(path)

    saved_path = default_storage.save(path, ContentFile(markdown.encode("utf-8")))

    try:
        url = default_storage.url(saved_path)
    except NotImplementedError:
        url = None

    send_mail(
        subject=gettext("Lesson %(lesson_name)s markdown file") % {"lesson_name": lesson.name},
        message=markdown,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[lesson.course.author.email],
    )

    return {"status": "ok", "lesson_id": lesson.pk, "path": saved_path, "url": url}


@shared_task(name="delete_exported_lessons")
def delete_exported_lessons() -> dict[str, Any]:
    """Delete all exported md files"""

    if not default_storage.exists(str(EXPORT_DIR)):
        return {"status": "ok", "deleted": 0}

    _, files = default_storage.listdir(str(EXPORT_DIR))

    deleted = 0
    errors = []
    for file_path in files:
        try:
            default_storage.delete(str(EXPORT_DIR / file_path))
            deleted += 1
        except Exception as e:
            errors.append(e)

    return {"status": "ok", "deleted": deleted, "errors": errors}
