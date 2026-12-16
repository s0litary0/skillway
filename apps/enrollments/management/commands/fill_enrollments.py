import random
from datetime import datetime
from typing import Any, Sequence

from django.contrib.auth import get_user_model
from django.core.management.base import (
    BaseCommand,
    CommandError,
    CommandParser,
)
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone

from apps.courses.models import Course
from apps.enrollments.models import (
    Enrollment,
    LessonBlockProgress,
    LessonProgress,
)
from apps.lessons.models import Lesson, LessonBlock

User = get_user_model()


class Command(BaseCommand):
    """Fill enrollments, lesson progress and block progress with demo data."""

    help = "Fill the enrollments app with demo data"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--per-student",
            type=int,
            default=2,
            help="How many courses each student joins (default 2)",
        )
        parser.add_argument(
            "--seed",
            type=int,
            default=None,
            help="Fixed seed, so the data is the same on every run",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete all enrollments data before filling",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        per_student: int = options["per_student"]
        if per_student < 1:
            raise CommandError("--per-student must be at least 1")

        rnd = random.Random(options["seed"])

        # all the reading is done here, no queries inside the loops below
        students = list(
            User.objects.filter(
                is_active=True, is_staff=False, deleted_at__isnull=True
            )
        )
        blocks = Prefetch(
            "blocks",
            queryset=LessonBlock.objects.filter(
                deleted_at__isnull=True
            ).order_by("order"),
            to_attr="active_blocks",
        )
        lessons = Prefetch(
            "lessons",
            queryset=Lesson.objects.filter(deleted_at__isnull=True)
            .order_by("order")
            .prefetch_related(blocks),
            to_attr="active_lessons",
        )
        courses = list(
            Course.objects.filter(deleted_at__isnull=True).prefetch_related(
                lessons
            )
        )

        if not students or not courses:
            raise CommandError(
                "Need active students and courses with lessons. "
                "Fill auths, courses and lessons first."
            )

        with transaction.atomic():
            if options["clear"]:
                Enrollment.objects.all().delete()
            counts = self._fill(students, courses, per_student, rnd)

        self.stdout.write(
            self.style.SUCCESS(
                "Done: {} enrollments, {} lesson progress, "
                "{} block progress".format(*counts)
            )
        )

    def _fill(
        self,
        students: Sequence[Any],
        courses: Sequence[Course],
        per_student: int,
        rnd: random.Random,
    ) -> tuple[int, int, int]:
        """Create all rows with 3 bulk_create calls."""

        now = timezone.now()

        # already joined pairs, so the unique constraint is not broken
        taken = set(
            Enrollment.objects.filter(deleted_at__isnull=True).values_list(
                "student_id", "course_id"
            )
        )

        plans: list[tuple[Enrollment, Course, int]] = []
        for student in students:
            free = [c for c in courses if (student.pk, c.pk) not in taken]
            for course in rnd.sample(free, min(per_student, len(free))):
                plans.append(self._plan(student, course, rnd, now))

        Enrollment.objects.bulk_create([plan[0] for plan in plans])

        lesson_rows: list[tuple[LessonProgress, Lesson]] = []
        for enrollment, course, done in plans:
            active_lessons: list[Lesson] = getattr(course, "active_lessons")

            # finished lessons plus one the student is working on
            for index, lesson in enumerate(active_lessons[: done + 1]):
                finished = index < done
                row = LessonProgress(
                    enrollment=enrollment,
                    lesson=lesson,
                    is_completed=finished,
                    completed_at=now if finished else None,
                )
                lesson_rows.append((row, lesson))

        LessonProgress.objects.bulk_create([row for row, _ in lesson_rows])

        block_rows: list[LessonBlockProgress] = []
        for lesson_progress, lesson in lesson_rows:
            active_blocks: list[LessonBlock] = getattr(lesson, "active_blocks")
            for number, block in enumerate(active_blocks):

                # an unfinished lesson must never have all blocks done
                is_completed = lesson_progress.is_completed or (
                    number == 0
                    and len(active_blocks) > 1
                    and rnd.random() < 0.5
                )
                block_rows.append(
                    LessonBlockProgress(
                        lesson_progress=lesson_progress,
                        lesson_block=block,
                        is_completed=is_completed,
                    )
                )

        LessonBlockProgress.objects.bulk_create(block_rows)
        return len(plans), len(lesson_rows), len(block_rows)

    @staticmethod
    def _plan(
        student: Any, course: Course, rnd: random.Random, now: datetime
    ) -> tuple[Enrollment, Course, int]:
        """Pick status and how many lessons are done for one enrollment."""

        total = len(getattr(course, "active_lessons"))
        status = rnd.choices(
            [
                Enrollment.Status.ACTIVE,
                Enrollment.Status.COMPLETED,
                Enrollment.Status.DROPPED,
            ],
            weights=[5, 3, 2],
        )[0]

        if not total:
            status = Enrollment.Status.ACTIVE

        if status == Enrollment.Status.COMPLETED:
            done = total
        else:

            done = rnd.randint(0, total - 1) if total else 0

        enrollment = Enrollment(
            student=student,
            course=course,
            status=status,
            progress=done * 100 // total if total else 0,
            completed_at=(
                now if status == Enrollment.Status.COMPLETED else None
            ),
        )
        return enrollment, course, done
