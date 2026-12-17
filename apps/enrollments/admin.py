from typing import TYPE_CHECKING, Any

from django import forms
from django.contrib import admin, messages
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, QuerySet
from django.http import HttpRequest
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import SafeString
from django.utils.translation import gettext_lazy as _
from redis.exceptions import RedisError

from apps.abstracts.admin import SoftDeleteAdminMixin
from apps.abstracts.filters import IsDeletedFilter
from apps.enrollments import services
from apps.enrollments.models import (
    Enrollment,
    LessonBlockProgress,
    LessonProgress,
)

# ModelAdmin[...] works only for mypy, at runtime Django raises TypeError
if TYPE_CHECKING:
    AdminBase = admin.ModelAdmin[Any]
    InlineBase = admin.TabularInline[Any, Any]
else:
    AdminBase = admin.ModelAdmin
    InlineBase = admin.TabularInline

STATUS_COLORS: dict[str, str] = {
    Enrollment.Status.ACTIVE: "#1f7a1f",
    Enrollment.Status.COMPLETED: "#1d5fbf",
    Enrollment.Status.DROPPED: "#b3261e",
}


class EnrollmentAdminForm(forms.ModelForm):  # type: ignore[type-arg]
    """Keeps the completion date in line with the status."""

    class Meta:
        model = Enrollment
        fields = "__all__"

    def clean(self) -> dict[str, Any]:
        """Set or remove the date, so the admin doesn't do it by hand."""

        data: dict[str, Any] = super().clean() or {}
        if data.get("status") == Enrollment.Status.COMPLETED:
            data["completed_at"] = data.get("completed_at") or timezone.now()
        else:
            data["completed_at"] = None
        return data


class LessonProgressAdminForm(forms.ModelForm):  # type: ignore[type-arg]
    """Same idea for one lesson."""

    class Meta:
        model = LessonProgress
        fields = "__all__"

    def clean(self) -> dict[str, Any]:
        """The date follows the checkbox."""

        data: dict[str, Any] = super().clean() or {}
        if data.get("is_completed"):
            data["completed_at"] = data.get("completed_at") or timezone.now()
        else:
            data["completed_at"] = None
        return data


class LessonProgressInline(InlineBase):
    """Lessons of one enrollment, only for viewing."""

    model = LessonProgress
    fields = ["lesson", "is_completed", "completed_at", "deleted_at"]
    readonly_fields = ["lesson", "is_completed", "completed_at", "deleted_at"]
    ordering = ["lesson__order"]
    classes = ["collapse"]
    show_change_link = True
    can_delete = False
    extra = 0

    def has_add_permission(
        self, request: HttpRequest, obj: Any = None
    ) -> bool:
        return False


class LessonBlockProgressInline(InlineBase):
    """Blocks of one lesson progress, only for viewing."""

    model = LessonBlockProgress
    fields = ["lesson_block", "is_completed", "deleted_at"]
    readonly_fields = ["lesson_block", "is_completed", "deleted_at"]
    ordering = ["lesson_block__order"]
    classes = ["collapse"]
    show_change_link = True
    can_delete = False
    extra = 0

    def has_add_permission(
        self, request: HttpRequest, obj: Any = None
    ) -> bool:
        return False


class EnrollmentAppAdmin(SoftDeleteAdminMixin, AdminBase):
    """Common settings of all 3 admin pages."""

    list_per_page = 20
    list_max_show_all = 100
    show_full_result_count = True
    save_on_top = True
    date_hierarchy = "created_at"
    ordering = ["-created_at"]
    actions = ["soft_delete_selected", "restore_selected"]
    base_readonly_fields: list[str] = ["id", "created_at", "deleted_at"]
    # fields that can't be changed after the object is created
    frozen_fields: list[str] = []

    def refresh(self, obj: Any) -> None:
        """Update cache and percents after a change, set in subclasses."""

        raise NotImplementedError

    def refresh_safely(self, request: HttpRequest, obj: Any) -> None:
        """Data is saved already, so no Redis must not break the page."""

        try:
            self.refresh(obj)
        except RedisError:
            self.message_user(
                request,
                _("Redis is not available, old cache lives up to 5 minutes."),
                messages.WARNING,
            )

    def get_readonly_fields(
        self, request: HttpRequest, obj: Any = None
    ) -> list[str]:
        fields = self.base_readonly_fields + list(self.readonly_fields)
        return fields + self.frozen_fields if obj else fields

    def save_model(
        self, request: HttpRequest, obj: Any, form: Any, change: bool
    ) -> None:
        super().save_model(request, obj, form, change)
        self.refresh_safely(request, obj)

    def delete_model(self, request: HttpRequest, obj: Any) -> None:
        """obj.delete() is our soft delete."""

        super().delete_model(request, obj)
        self.refresh_safely(request, obj)

    @admin.action(description=_("Soft delete selected objects"))
    def soft_delete_selected(
        self, request: HttpRequest, queryset: QuerySet[Any]
    ) -> None:
        items = list(queryset)  # update() skips save(), remember them first
        super().soft_delete_selected(request, queryset)
        for item in items:
            self.refresh_safely(request, item)

    @admin.action(description=_("Restore selected objects"))
    def restore_selected(
        self, request: HttpRequest, queryset: QuerySet[Any]
    ) -> None:
        items = list(queryset)
        try:
            with transaction.atomic():
                super().restore_selected(request, queryset)
        except IntegrityError:
            # there is already a live copy of the same record
            self.message_user(
                request,
                _("Can't restore: the same active record already exists."),
                messages.ERROR,
            )
            return
        for item in items:
            self.refresh_safely(request, item)

    @admin.display(description=_("Deleted"), boolean=True)
    def is_deleted(self, obj: Any) -> bool:
        return obj.deleted_at is not None


@admin.register(Enrollment)
class EnrollmentAdmin(EnrollmentAppAdmin):
    """Who joined which course."""

    form = EnrollmentAdminForm
    inlines = [LessonProgressInline]
    list_display = [
        "id",
        "student",
        "course",
        "colored_status",
        "progress_bar",
        "lessons_done",
        "created_at",
        "completed_at",
        "is_deleted",
    ]
    list_display_links = ["id", "student"]
    list_select_related = ["student", "course"]
    list_filter = [
        IsDeletedFilter,
        "status",
        ("course", admin.RelatedOnlyFieldListFilter),
        "created_at",
    ]
    search_fields = [
        "student__email",
        "student__first_name",
        "student__last_name",
        "course__name",
    ]
    search_help_text = _("Search by student email, name or course")
    raw_id_fields = ["student", "course"]
    readonly_fields = ["progress", "updated_at"]
    frozen_fields = ["student", "course"]
    actions = [*EnrollmentAppAdmin.actions, "drop_selected"]
    fieldsets = [
        (
            _("Basic information"),
            {"fields": [("id", "student"), "course", "status"]},
        ),
        (_("Progress"), {"fields": ["progress"]}),
        (
            _("Date and time information"),
            {
                "fields": [
                    ("created_at", "updated_at"),
                    ("completed_at", "deleted_at"),
                ],
                "classes": ["collapse"],
            },
        ),
    ]

    def get_queryset(self, request: HttpRequest) -> QuerySet[Any]:
        """Count finished lessons in one query, not one per row."""

        queryset: QuerySet[Any] = super().get_queryset(request)
        counted: QuerySet[Any] = (
            queryset
            .annotate(
                done_count=Count(
                    "lesson_progress",
                    filter=Q(
                        lesson_progress__is_completed=True,
                        lesson_progress__deleted_at__isnull=True,
                    ),
                )
            )
        )
        return counted

    def refresh(self, obj: Enrollment) -> None:
        services.clear_enrollment_cache(obj)

    @admin.display(description=_("Status"), ordering="status")
    def colored_status(self, obj: Enrollment) -> SafeString:
        return format_html(
            '<b style="color: {};">{}</b>',
            STATUS_COLORS[obj.status],
            obj.get_status_display(),
        )

    @admin.display(description=_("Progress"), ordering="progress")
    def progress_bar(self, obj: Enrollment) -> SafeString:
        return format_html(
            '<progress value="{}" max="100"></progress> {}%',
            obj.progress,
            obj.progress,
        )

    @admin.display(description=_("Lessons done"), ordering="done_count")
    def lessons_done(self, obj: Enrollment) -> int:
        done: int = getattr(obj, "done_count")
        return done

    @admin.action(description=_("Drop selected active enrollments"))
    def drop_selected(
        self, request: HttpRequest, queryset: QuerySet[Enrollment]
    ) -> None:
        """Only active ones, the same rule as in the API."""

        items = list(
            queryset.filter(
                status=Enrollment.Status.ACTIVE, deleted_at__isnull=True
            )
        )
        for item in items:
            item.status = Enrollment.Status.DROPPED
            item.save(update_fields=["status", "updated_at"])
            self.refresh_safely(request, item)
        self.message_user(
            request,
            _("Dropped: %(count)s") % {"count": len(items)},
            messages.SUCCESS,
        )


@admin.register(LessonProgress)
class LessonProgressAdmin(EnrollmentAppAdmin):
    """Progress by lesson."""

    form = LessonProgressAdminForm
    inlines = [LessonBlockProgressInline]
    list_display = [
        "id",
        "student_email",
        "course_name",
        "lesson",
        "is_completed",
        "blocks_done",
        "completed_at",
        "is_deleted",
    ]
    list_display_links = ["id", "student_email"]
    list_select_related = [
        "enrollment__student",
        "enrollment__course",
        "lesson",
    ]
    list_filter = [
        IsDeletedFilter,
        "is_completed",
        ("lesson__course", admin.RelatedOnlyFieldListFilter),
        "created_at",
    ]
    search_fields = [
        "enrollment__student__email",
        "enrollment__course__name",
        "lesson__name",
    ]
    search_help_text = _("Search by student email, course or lesson")
    raw_id_fields = ["enrollment", "lesson"]
    readonly_fields = ["updated_at"]
    frozen_fields = ["enrollment", "lesson"]
    fieldsets = [
        (
            _("Basic information"),
            {"fields": ["id", "enrollment", "lesson", "is_completed"]},
        ),
        (
            _("Date and time information"),
            {
                "fields": [
                    ("created_at", "updated_at"),
                    ("completed_at", "deleted_at"),
                ],
                "classes": ["collapse"],
            },
        ),
    ]

    def get_queryset(self, request: HttpRequest) -> QuerySet[Any]:
        queryset: QuerySet[Any] = super().get_queryset(request)
        counted: QuerySet[Any] = (
            queryset
            .annotate(
                done_count=Count(
                    "block_progress",
                    filter=Q(
                        block_progress__is_completed=True,
                        block_progress__deleted_at__isnull=True,
                    ),
                )
            )
        )
        return counted

    def refresh(self, obj: LessonProgress) -> None:
        services.recalculate_enrollment_progress(obj.enrollment)

    @admin.display(
        description=_("Student"), ordering="enrollment__student__email"
    )
    def student_email(self, obj: LessonProgress) -> str:
        return obj.enrollment.student.email

    @admin.display(
        description=_("Course"), ordering="enrollment__course__name"
    )
    def course_name(self, obj: LessonProgress) -> str:
        return obj.enrollment.course.name

    @admin.display(description=_("Blocks done"), ordering="done_count")
    def blocks_done(self, obj: LessonProgress) -> int:
        done: int = getattr(obj, "done_count")
        return done


@admin.register(LessonBlockProgress)
class LessonBlockProgressAdmin(EnrollmentAppAdmin):
    """Progress by block."""

    list_display = [
        "id",
        "student_email",
        "lesson_name",
        "lesson_block",
        "block_type",
        "is_completed",
        "created_at",
        "is_deleted",
    ]
    list_display_links = ["id", "student_email"]
    list_editable = ["is_completed"]
    list_select_related = [
        "lesson_progress__enrollment__student",
        "lesson_progress__enrollment__course",
        "lesson_progress__lesson",
        "lesson_block__lesson",
    ]
    list_filter = [
        IsDeletedFilter,
        "is_completed",
        "lesson_block__type",
        "created_at",
    ]
    search_fields = [
        "lesson_progress__enrollment__student__email",
        "lesson_block__name",
        "lesson_block__lesson__name",
    ]
    search_help_text = _("Search by student email, block or lesson")
    raw_id_fields = ["lesson_progress", "lesson_block"]
    frozen_fields = ["lesson_progress", "lesson_block"]
    fieldsets = [
        (
            _("Basic information"),
            {
                "fields": [
                    "id",
                    "lesson_progress",
                    "lesson_block",
                    "is_completed",
                ]
            },
        ),
        (
            _("Date and time information"),
            {
                "fields": [("created_at", "deleted_at")],
                "classes": ["collapse"],
            },
        ),
    ]

    def refresh(self, obj: LessonBlockProgress) -> None:
        services.sync_lesson_completion(obj.lesson_progress)

    @admin.display(
        description=_("Student"),
        ordering="lesson_progress__enrollment__student__email",
    )
    def student_email(self, obj: LessonBlockProgress) -> str:
        return obj.lesson_progress.enrollment.student.email

    @admin.display(
        description=_("Lesson"), ordering="lesson_block__lesson__name"
    )
    def lesson_name(self, obj: LessonBlockProgress) -> str:
        return obj.lesson_block.lesson.name

    @admin.display(description=_("Type"), ordering="lesson_block__type")
    def block_type(self, obj: LessonBlockProgress) -> str:
        return obj.lesson_block.get_type_display()
