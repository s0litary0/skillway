from typing import Any

from django.contrib import admin
from django.db.models import Avg, Count, Model, Q, QuerySet
from django.http import HttpRequest

from apps.abstracts.admin import DeletedFilter, SoftDeleteAdminMixin
from apps.courses.models import Category, Course, Review


class ReviewInline(admin.TabularInline):
    """Reviews of the course inside the course page (read only)"""

    model = Review
    extra = 0
    can_delete = False
    fields = ["author", "rating", "comment", "created_at", "deleted_at"]
    readonly_fields = [
        "author",
        "rating",
        "comment",
        "created_at",
        "deleted_at",
    ]

    def has_add_permission(
        self, request: HttpRequest, obj: Model | None = None
    ) -> bool:
        return False


@admin.register(Category)
class CategoryAdmin(SoftDeleteAdminMixin, admin.ModelAdmin):
    list_display = ["id", "name", "courses_count", "created_at", "deleted_at"]
    list_filter = [DeletedFilter]
    search_fields = ["name"]
    readonly_fields = ["created_at"]

    def get_queryset(self, request: HttpRequest) -> QuerySet[Any]:
        return (
            super()
            .get_queryset(request)
            .annotate(
                _courses_count=Count(
                    "courses",
                    filter=Q(courses__deleted_at__isnull=True),
                    distinct=True,
                )
            )
        )

    @admin.display(description="Courses", ordering="_courses_count")
    def courses_count(self, obj: Category) -> int:
        return getattr(obj, "_courses_count")


@admin.register(Course)
class CourseAdmin(SoftDeleteAdminMixin, admin.ModelAdmin):
    list_display = [
        "id",
        "name",
        "author",
        "students_count",
        "reviews_count",
        "avg_rating",
        "created_at",
        "deleted_at",
    ]
    list_filter = [DeletedFilter, "categories", "created_at"]
    search_fields = ["name", "description", "author__email"]
    list_select_related = ["author"]
    date_hierarchy = "created_at"
    filter_horizontal = ["categories"]
    readonly_fields = ["created_at"]
    inlines = [ReviewInline]

    def get_queryset(self, request: HttpRequest) -> QuerySet[Any]:
        return (
            super()
            .get_queryset(request)
            .annotate(
                _students=Count(
                    "enrollments",
                    filter=Q(enrollments__deleted_at__isnull=True),
                    distinct=True,
                ),
                _reviews=Count(
                    "reviews",
                    filter=Q(reviews__deleted_at__isnull=True),
                    distinct=True,
                ),
                _avg=Avg(
                    "reviews__rating",
                    filter=Q(reviews__deleted_at__isnull=True),
                ),
            )
        )

    @admin.display(description="Students", ordering="_students")
    def students_count(self, obj: Course) -> int:
        return getattr(obj, "_students")

    @admin.display(description="Reviews", ordering="_reviews")
    def reviews_count(self, obj: Course) -> int:
        return getattr(obj, "_reviews")

    @admin.display(description="Avg rating", ordering="_avg")
    def avg_rating(self, obj: Course) -> str:
        avg: float | None = getattr(obj, "_avg")
        return f"{avg:.1f}" if avg is not None else "-"


@admin.register(Review)
class ReviewAdmin(SoftDeleteAdminMixin, admin.ModelAdmin):
    list_display = [
        "id",
        "course",
        "author",
        "rating",
        "created_at",
        "deleted_at",
    ]
    list_filter = [DeletedFilter, "rating"]
    search_fields = ["comment", "course__name", "author__email"]
    list_select_related = ["course", "author"]
    raw_id_fields = ["course", "author"]
    readonly_fields = ["created_at"]
