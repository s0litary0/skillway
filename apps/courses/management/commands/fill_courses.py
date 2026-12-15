import random
from argparse import ArgumentParser
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.auths.models import User
from apps.courses.models import Category, Course, Review
from apps.enrollments.models import Enrollment

SEED_PASSWORD: str = "Pass12345!"
SEED_EMAIL_DOMAIN: str = "example.com"
DEFAULT_RANDOM_SEED: int = 42

DEFAULT_TEACHERS: int = 3
DEFAULT_STUDENTS: int = 12
DEFAULT_COURSES: int = 12
MAX_CATEGORIES_PER_COURSE: int = 3
MAX_STUDENTS_PER_COURSE: int = 8
REVIEW_PROBABILITY: float = 0.7

CATEGORY_NAMES: tuple[str, ...] = (
    "Python",
    "Web development",
    "Data science",
    "Design",
    "Mobile development",
    "DevOps",
    "Databases",
    "Cyber security",
    "Machine learning",
    "Game development",
)
COURSE_TOPICS: tuple[str, ...] = (
    "Django",
    "FastAPI",
    "React",
    "PostgreSQL",
    "Docker",
    "Pandas",
    "Figma",
    "Flutter",
    "Kubernetes",
    "Unity",
    "Redis",
    "Celery",
)
COURSE_LEVELS: tuple[str, ...] = ("for beginners", "in practice", "advanced")
FIRST_NAMES: tuple[str, ...] = (
    "Emily",
    "Daniel",
    "Aida",
    "Marat",
    "Sofia",
    "Timur",
    "Alina",
    "Ruslan",
)
LAST_NAMES: tuple[str, ...] = (
    "Johnson",
    "Smith",
    "Nurlanov",
    "Ivanova",
    "Sarsenov",
    "Brown",
)
REVIEW_COMMENTS: tuple[str, ...] = (
    "Great course, everything is clear.",
    "Useful practice and a good teacher.",
    "Too fast for me, but the material is good.",
    "Would like more homework.",
    "The best course on this topic.",
    "",
)
STATUS_WEIGHTS: dict[str, int] = {
    Enrollment.Status.ACTIVE: 5,
    Enrollment.Status.COMPLETED: 3,
    Enrollment.Status.DROPPED: 1,
}
RATING_WEIGHTS: dict[int, int] = {1: 1, 2: 1, 3: 3, 4: 6, 5: 8}


class Command(BaseCommand):
    """Fill the database with the test data of the courses app"""

    help = (
        "Creates users, categories, courses, enrollments and reviews. "
        "Safe to run many times: existing objects are not duplicated."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--teachers", type=int, default=DEFAULT_TEACHERS)
        parser.add_argument("--students", type=int, default=DEFAULT_STUDENTS)
        parser.add_argument("--courses", type=int, default=DEFAULT_COURSES)
        parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED)
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete the data created by this command and exit.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if (
            not options["clear"]
            and min(options["teachers"], options["students"]) < 1
        ):
            raise CommandError("Need at least 1 teacher and 1 student.")

        random.seed(options["seed"])
        with transaction.atomic():
            if options["clear"]:
                self.clear()
                return

            categories = self.create_categories()
            teachers = self.create_users("teacher", options["teachers"])
            students = self.create_users("student", options["students"])
            new_courses = self.create_courses(
                options["courses"], teachers, categories
            )
            new_enrollments = self.create_enrollments(new_courses, students)
            new_reviews = self.create_reviews(new_enrollments)

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Categories: {Category.objects.count()}, "
                f"courses: {Course.objects.count()}, "
                f"enrollments: {Enrollment.objects.count()}, "
                f"reviews: {Review.objects.count()}. "
                f"New in this run: {len(new_courses)} courses, "
                f"{len(new_enrollments)} enrollments, "
                f"{len(new_reviews)} reviews. "
                f"Password of the test users: {SEED_PASSWORD}"
            )
        )

    def clear(self) -> None:
        """Remove the test data for real (not a soft delete)"""

        users = User.objects.filter(email__endswith=f"@{SEED_EMAIL_DOMAIN}")
        Review.objects.filter(author__in=users).delete()
        Enrollment.objects.filter(student__in=users).delete()
        Course.objects.filter(author__in=users).delete()
        users.delete()
        Category.objects.filter(
            name__in=CATEGORY_NAMES, courses__isnull=True
        ).delete()
        self.stdout.write(self.style.WARNING("Test data was deleted."))

    def create_categories(self) -> list[Category]:
        categories: list[Category] = []
        for name in CATEGORY_NAMES:
            category = Category.objects.filter(
                name__iexact=name, deleted_at__isnull=True
            ).first()
            if category is None:
                category = Category.objects.create(
                    name=name, description=f"Courses about {name.lower()}."
                )
            categories.append(category)
        return categories

    def create_users(self, role: str, count: int) -> list[User]:
        users: list[User] = []
        for number in range(1, count + 1):
            email = f"{role}{number}@{SEED_EMAIL_DOMAIN}"
            user = User.objects.filter(email=email).first()
            if user is None:
                user = User.objects.create_user(  # type: ignore[call-arg]
                    email=email,
                    password=SEED_PASSWORD,
                    first_name=random.choice(FIRST_NAMES),
                    last_name=random.choice(LAST_NAMES),
                    role=role,
                )
            users.append(user)
        return users

    def create_courses(
        self,
        count: int,
        teachers: list[User],
        categories: list[Category],
    ) -> list[Course]:
        created: list[Course] = []
        for number in range(count):
            topic = COURSE_TOPICS[number % len(COURSE_TOPICS)]
            level = COURSE_LEVELS[
                (number // len(COURSE_TOPICS)) % len(COURSE_LEVELS)
            ]
            author = teachers[number % len(teachers)]
            name = f"{topic} {level}"
            course = Course.objects.filter(
                author=author, name__iexact=name, deleted_at__isnull=True
            ).first()
            if course is not None:
                continue
            course = Course.objects.create(
                name=name,
                description=f"{topic} step by step, {level}.",
                author=author,
            )
            course.categories.set(
                random.sample(
                    categories,
                    random.randint(1, MAX_CATEGORIES_PER_COURSE),
                )
            )
            created.append(course)
        return created

    def create_enrollments(
        self, courses: list[Course], students: list[User]
    ) -> list[Enrollment]:
        enrollments: list[Enrollment] = []
        for course in courses:
            joined = random.sample(
                students,
                random.randint(1, min(MAX_STUDENTS_PER_COURSE, len(students))),
            )
            for student in joined:
                enrollment = Enrollment.objects.filter(
                    student=student, course=course, deleted_at__isnull=True
                ).first()
                if enrollment is None:
                    enrollment = self.make_enrollment(student, course)
                enrollments.append(enrollment)
        return enrollments

    def make_enrollment(self, student: User, course: Course) -> Enrollment:
        status = random.choices(
            list(STATUS_WEIGHTS), weights=list(STATUS_WEIGHTS.values())
        )[0]
        if status == Enrollment.Status.COMPLETED:
            progress, completed_at = 100, timezone.now()
        elif status == Enrollment.Status.DROPPED:
            progress, completed_at = random.randint(0, 60), None
        else:
            progress, completed_at = random.randint(1, 99), None
        return Enrollment.objects.create(
            student=student,
            course=course,
            status=status,
            progress=progress,
            completed_at=completed_at,
        )

    def create_reviews(self, enrollments: list[Enrollment]) -> list[Review]:
        reviews: list[Review] = []
        for enrollment in enrollments:
            if enrollment.status == Enrollment.Status.DROPPED:
                continue
            if random.random() > REVIEW_PROBABILITY:
                continue
            exists = Review.objects.filter(
                course=enrollment.course,
                author=enrollment.student,
                deleted_at__isnull=True,
            ).exists()
            if exists:
                continue
            reviews.append(
                Review.objects.create(
                    course=enrollment.course,
                    author=enrollment.student,
                    rating=random.choices(
                        list(RATING_WEIGHTS),
                        weights=list(RATING_WEIGHTS.values()),
                    )[0],
                    comment=random.choice(REVIEW_COMMENTS),
                )
            )
        return reviews