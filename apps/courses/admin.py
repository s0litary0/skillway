from typing import Any

from django.contrib import admin
from django.db.models import Avg, Count, Model, Q, QuerySet
from django.http import HttpRequest
from django.utils.html import format_html
from django.utils.safestring import SafeString
from django.utils.translation import gettext_lazy as _

from apps.abstracts.admin import DeletedFilter, SoftDeleteAdminMixin
from apps.courses.models import Category, Course, Review

SERVICE_FIELDSET: tuple[Any, Any] = (
    _("Service info"),
    {"fields": ("created_at", "deleted_at"), "classes": ("collapse",)},
)


class ReviewInline(admin.TabularInline):
    """Reviews of the course inside the course page (read only)"""

    model = Review
    extra = 0
    can_delete = False
    show_change_link = True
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
    list_display_links = ["id", "name"]
    list_filter = [DeletedFilter, "created_at"]
    search_fields = ["name", "description"]
    ordering = ["name"]
    list_per_page = 25
    date_hierarchy = "created_at"
    save_on_top = True
    readonly_fields = ["created_at", "deleted_at"]
    fieldsets = [
        (None, {"fields": ("name", "description")}),
        SERVICE_FIELDSET,
    ]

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

    @admin.display(description=_("Courses"), ordering="_courses_count")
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
    list_display_links = ["id", "name"]
    list_filter = [DeletedFilter, "categories", "created_at"]
    search_fields = ["name", "description", "author__email"]
    ordering = ["-created_at"]
    list_per_page = 20
    list_select_related = ["author"]
    date_hierarchy = "created_at"
    autocomplete_fields = ["author"]
    filter_horizontal = ["categories"]
    save_on_top = True
    readonly_fields = ["image_preview", "created_at", "deleted_at"]
    inlines = [ReviewInline]
    fieldsets = [
        (None, {"fields": ("name", "description")}),
        (_("Cover"), {"fields": ("image", "image_preview")}),
        (_("Relations"), {"fields": ("author", "categories")}),
        SERVICE_FIELDSET,
    ]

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

    @admin.display(description=_("Students"), ordering="_students")
    def students_count(self, obj: Course) -> int:
        return getattr(obj, "_students")

    @admin.display(description=_("Reviews"), ordering="_reviews")
    def reviews_count(self, obj: Course) -> int:
        return getattr(obj, "_reviews")

    @admin.display(description=_("Avg rating"), ordering="_avg")
    def avg_rating(self, obj: Course) -> str:
        avg: float | None = getattr(obj, "_avg")
        return f"{avg:.1f}" if avg is not None else "-"

    @admin.display(description=_("Preview"))
    def image_preview(self, obj: Course) -> SafeString | str:
        if not obj.image:
            return "-"
        return format_html(
            '<img src="{}" style="max-height: 120px;">', obj.image.url
        )


@admin.register(Review)
class ReviewAdmin(SoftDeleteAdminMixin, admin.ModelAdmin):
    list_display = [
        "id",
        "course",
        "author",
        "rating",
        "short_comment",
        "created_at",
        "deleted_at",
    ]
    list_display_links = ["id", "course"]
    list_filter = [DeletedFilter, "rating", "created_at"]
    search_fields = ["comment", "course__name", "author__email"]
    ordering = ["-created_at"]
    list_per_page = 25
    list_select_related = ["course", "author"]
    date_hierarchy = "created_at"
    autocomplete_fields = ["author"]
    raw_id_fields = ["course"]
    save_on_top = True
    readonly_fields = ["created_at", "deleted_at"]
    fieldsets = [
        (_("Review"), {"fields": ("course", "author", "rating", "comment")}),
        SERVICE_FIELDSET,
    ]

    @admin.display(description=_("Comment"))
    def short_comment(self, obj: Review) -> str:
        comment: str = obj.comment
        return comment if len(comment) <= 40 else f"{comment[:40]}..."