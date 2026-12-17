from argparse import ArgumentParser
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand

from apps.courses.management.commands.fill_courses import (
    DEFAULT_COURSES,
    DEFAULT_RANDOM_SEED,
    DEFAULT_STUDENTS,
    DEFAULT_TEACHERS,
)
from apps.lessons.management.commands.generate_lessons import (
    DEFAULT_ANSWERS_PER_QUESTION_COUNT,
    DEFAULT_LESSONS_PER_COURSE_COUNT,
    DEFAULT_QUESTIONS_PER_TEST_COUNT,
)
from apps.lessons.models import Lesson


class Command(BaseCommand):
    """Run fill_courses and then generate_lessons in one go."""

    help = "Fills the database: courses first, then lessons."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--teachers", type=int, default=DEFAULT_TEACHERS)
        parser.add_argument("--students", type=int, default=DEFAULT_STUDENTS)
        parser.add_argument("--courses", type=int, default=DEFAULT_COURSES)
        parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED)
        parser.add_argument(
            "--lessons-per-course",
            type=int,
            default=DEFAULT_LESSONS_PER_COURSE_COUNT,
        )
        parser.add_argument(
            "--questions-per-test",
            type=int,
            default=DEFAULT_QUESTIONS_PER_TEST_COUNT,
        )
        parser.add_argument(
            "--answers-per-question",
            type=int,
            default=DEFAULT_ANSWERS_PER_QUESTION_COUNT,
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete the data of both commands and exit.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if options["clear"]:
            # Lessons depend on courses, so remove them first.
            self.stdout.write("1/2 Clearing lessons...")
            call_command("generate_lessons", clear=True)
            self.stdout.write("2/2 Clearing courses...")
            call_command("fill_courses", clear=True)
            return

        self.stdout.write("1/2 Filling courses...")
        call_command(
            "fill_courses",
            teachers=options["teachers"],
            students=options["students"],
            courses=options["courses"],
            seed=options["seed"],
        )

        if Lesson.objects.exists():
            self.stdout.write(
                self.style.WARNING("2/2 Lessons already exist, skipped.")
            )
        else:
            self.stdout.write("2/2 Filling lessons...")
            call_command(
                "generate_lessons",
                lessons_per_course=options["lessons_per_course"],
                questions_per_test=options["questions_per_test"],
                answers_per_question=options["answers_per_question"],
            )

        self.stdout.write(self.style.SUCCESS("Database is filled."))
