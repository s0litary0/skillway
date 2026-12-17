from typing import Any
from argparse import ArgumentParser
from faker import Faker

from django.core.management.base import BaseCommand, CommandError
from django.db.transaction import atomic

from apps.courses.management.commands.fill_courses import DEFAULT_RANDOM_SEED
from apps.courses.models import Course
from apps.lessons.models import Lesson, LessonBlock, TestQuestion, TestQuestionAnswer


DEFAULT_LESSONS_PER_COURSE_COUNT: int = 3
DEFAULT_QUESTIONS_PER_TEST_COUNT: int = 3
DEFAULT_ANSWERS_PER_QUESTION_COUNT: int = 4


faker = Faker()


class Command(BaseCommand):
    """Fill the database with the test data of the lessons app"""

    help = "Create lessons, lesson blocks and test questions"

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--lessons-per-course", type=int, default=DEFAULT_LESSONS_PER_COURSE_COUNT
        )
        parser.add_argument(
            "--questions-per-test", type=int, default=DEFAULT_QUESTIONS_PER_TEST_COUNT
        )
        parser.add_argument(
            "--answers-per-question",
            type=int,
            default=DEFAULT_ANSWERS_PER_QUESTION_COUNT,
        )
        # parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED)
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete the data created by this command and exit.",
        )

    def _clear(self) -> None:
        """Remove the test data for real (not a soft delete)"""

        TestQuestionAnswer.objects.all().delete()
        TestQuestion.objects.all().delete()
        LessonBlock.objects.all().delete()
        Lesson.objects.all().delete()
        self.stdout.write(self.style.WARNING("Test data was deleted."))

    def _test_questions_to_create(
        self,
        questions_per_test_count: int,
        answers_per_question_count: int,
        blocks: list[LessonBlock],
    ) -> tuple[list[TestQuestion], list[TestQuestionAnswer]]:
        """
        Create TestQuestion instances
        Returns tuple of questions to create and answers to create
        """

        test_questions_to_create: list[TestQuestion] = []
        test_question_answers_to_create: list[TestQuestionAnswer] = []

        for block in blocks:
            if block.type != LessonBlock.Type.TEST_QUESTIONS:
                continue

            for _ in range(questions_per_test_count):
                test_question = TestQuestion(
                    block=block,
                    question=faker.sentence(nb_words=20),
                    hint=faker.sentence(nb_words=10),
                )
                test_questions_to_create.append(test_question)

                test_question_answers_to_create.extend(
                    self._test_question_answers_to_create(
                        answers_per_question_count=answers_per_question_count,
                        test_question=test_question,
                    )
                )

        return test_questions_to_create, test_question_answers_to_create

    def _test_question_answers_to_create(
        self, answers_per_question_count: int, test_question: TestQuestion
    ) -> list[TestQuestionAnswer]:
        """Create TestQuestionAnswer instances"""

        correct_answer_order = faker.random_int(
            min=0, max=answers_per_question_count - 1
        )

        test_question_answers_to_create: list[TestQuestionAnswer] = []
        for answer_order in range(answers_per_question_count):
            is_correct = correct_answer_order == answer_order
            test_question_answer = TestQuestionAnswer(
                text=faker.sentence(nb_words=10),
                test_question=test_question,
                is_correct=is_correct,
            )
            test_question_answers_to_create.append(test_question_answer)

        return test_question_answers_to_create

    @atomic
    def handle(self, *args: Any, **options: Any) -> None:
        """Run command"""

        if options["clear"]:
            self._clear()
            return

        lessons_count = options["lessons_per_course"]
        questions_per_test_count = options["questions_per_test"]
        answers_per_question_count = options["answers_per_question"]

        if lessons_count < 0 or questions_per_test_count < 0:
            raise CommandError("Counts can not be negative")

        if answers_per_question_count < 2:
            raise CommandError("Each test question must have at least 2 answers")

        courses = Course.objects.filter(deleted_at__isnull=True)

        if not courses.exists():
            raise CommandError("No courses found")

        created_lessons = 0
        created_lesson_blocks = 0
        created_test_questions = 0
        created_test_question_answers = 0

        if Lesson.objects.count() != 0:
            raise CommandError("Command is runable only once, with no lessons data")

        lessons_to_create: list[Lesson] = []
        for course in courses:
            for lesson_order in range(1, lessons_count + 1):
                lesson = Lesson(
                    name=faker.catch_phrase(),
                    description=faker.paragraph(nb_sentences=1),
                    course=course,
                    order=lesson_order,
                )
                lessons_to_create.append(lesson)

        created_lesson_objs = Lesson.objects.bulk_create(lessons_to_create)
        created_lessons += len(created_lesson_objs)

        block_to_create: list[LessonBlock] = []
        for lesson in created_lesson_objs:
            block_types = [
                {
                    "type": LessonBlock.Type.TEXT,
                    "name": faker.catch_phrase(),
                    "description": faker.paragraph(nb_sentences=1),
                    "payload": {"text": faker.text()},
                },
                {
                    "type": LessonBlock.Type.VIDEO,
                    "name": faker.catch_phrase(),
                    "description": faker.paragraph(nb_sentences=1),
                    "payload": {"video_url": faker.url()},
                },
                {
                    "type": LessonBlock.Type.TEST_QUESTIONS,
                    "name": faker.catch_phrase(),
                    "description": faker.paragraph(nb_sentences=1),
                },
            ]

            for block_order, block_data in enumerate(block_types, start=1):
                block = LessonBlock(lesson=lesson, order=block_order, **block_data)
                block_to_create.append(block)

        created_block_objs = LessonBlock.objects.bulk_create(block_to_create)
        created_lesson_blocks += len(created_block_objs)

        block_questions_to_create, block_question_answers_to_create = (
            self._test_questions_to_create(
                questions_per_test_count=questions_per_test_count,
                answers_per_question_count=answers_per_question_count,
                blocks=created_block_objs,
            )
        )

        created_test_question_objs = TestQuestion.objects.bulk_create(
            block_questions_to_create
        )
        created_test_questions += len(created_test_question_objs)

        created_test_question_answer_objs = (
            TestQuestionAnswer.objects.bulk_create(
                block_question_answers_to_create
            )
        )
        created_test_question_answers += len(created_test_question_answer_objs)


        self.stdout.write(
            self.style.SUCCESS(
                f"Lessons: \t\t{created_lessons}\n"
                f"Lesson blocks: \t\t{created_lesson_blocks}\n"
                f"Test questions: \t\t{created_test_questions}\n"
                f"Test question answers: \t\t{created_test_question_answers}\n"
            )
        )
