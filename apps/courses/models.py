from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from apps.abstracts.models import AbstractBaseModel


class Category(AbstractBaseModel):
    """Category of the courses (Python, Web, Design...)"""

    NAME_MAX_LENGTH = 100

    name = models.CharField(
        max_length=NAME_MAX_LENGTH,
        verbose_name=_("name"),
        help_text=_("Unique name of the category (case insensitive)."),
    )
    description = models.TextField(
        blank=True,
        verbose_name=_("description"),
        help_text=_("Short description of the category."),
    )

    class Meta:
        ordering = ["name"]
        verbose_name = _("category")
        verbose_name_plural = _("categories")
        indexes = [
            models.Index(fields=["name"], name="category_name_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                condition=models.Q(deleted_at__isnull=True),
                name="unique_active_category_name",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class Course(AbstractBaseModel):
    """Course which is created by the author"""

    NAME_MAX_LENGTH = 200

    name = models.CharField(
        max_length=NAME_MAX_LENGTH,
        verbose_name=_("name"),
        help_text=_("Name of the course, unique for one author."),
    )
    description = models.TextField(
        verbose_name=_("description"),
        help_text=_("What the students will learn."),
    )
    image = models.ImageField(
        upload_to="photos/courses/",
        blank=True,
        null=True,
        verbose_name=_("image"),
        help_text=_("Cover of the course."),
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="courses",
        verbose_name=_("author"),
        help_text=_("User who created the course."),
    )
    categories = models.ManyToManyField(
        Category,
        related_name="courses",
        verbose_name=_("categories"),
        help_text=_("At least one category."),
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("course")
        verbose_name_plural = _("courses")
        indexes = [
            models.Index(fields=["-created_at"], name="course_created_idx"),
            models.Index(
                fields=["author", "-created_at"], name="course_author_idx"
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                "author",
                Lower("name"),
                condition=models.Q(deleted_at__isnull=True),
                name="unique_active_course_name_per_author",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class Review(AbstractBaseModel):
    """Review of the course (rating from 1 to 5 and a comment)"""

    RATING_MIN = 1
    RATING_MAX = 5

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="reviews",
        verbose_name=_("course"),
        help_text=_("Reviewed course."),
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews",
        verbose_name=_("author"),
        help_text=_("Student who left the review."),
    )
    rating = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(RATING_MIN),
            MaxValueValidator(RATING_MAX),
        ],
        verbose_name=_("rating"),
        help_text=_("From 1 to 5."),
    )
    comment = models.TextField(
        blank=True,
        verbose_name=_("comment"),
        help_text=_("Text of the review."),
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("review")
        verbose_name_plural = _("reviews")
        indexes = [
            models.Index(
                fields=["course", "-created_at"], name="review_course_idx"
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["course", "author"],
                condition=models.Q(deleted_at__isnull=True),
                name="unique_active_review_per_student",
            ),
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name="review_rating_from_1_to_5",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.course} - {self.rating}"