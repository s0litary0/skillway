from typing import Any

from django.contrib import admin, messages
from django.contrib.admin import site
from django.db.models import QuerySet
from django.http import HttpRequest
from django.utils import timezone

site.disable_action("delete_selected")
site.empty_value_display = "---"


class DeletedFilter(admin.SimpleListFilter):
    """filter for the soft deleted obj (deleted_at field)"""

    title = "deleted"
    parameter_name = "deleted"

    def lookups(
        self, request: HttpRequest, model_admin: Any
    ) -> list[tuple[str, str]]:
        return [
            ("no", "Active"),
            ("yes", "Deleted"),
        ]

    def queryset(
        self, request: HttpRequest, queryset: QuerySet[Any]
    ) -> QuerySet[Any]:
        if self.value() == "no":
            return queryset.filter(deleted_at__isnull=True)
        if self.value() == "yes":
            return queryset.filter(deleted_at__isnull=False)
        return queryset


class SoftDeleteAdminMixin(admin.ModelAdmin):  # type: ignore[type-arg]
    """
    Admin actions for the models with the deleted_at field.
    The default "delete_selected" is disabled above
    (it deletes rows for real).
    """

    actions = ["soft_delete_selected", "restore_selected"]

    @admin.action(description="Soft delete selected objects")
    def soft_delete_selected(
        self, request: HttpRequest, queryset: QuerySet[Any]
    ) -> None:
        count: int = queryset.filter(deleted_at__isnull=True).update(
            deleted_at=timezone.now()
        )
        self.message_user(request, f"Deleted: {count}", messages.SUCCESS)

    @admin.action(description="Restore selected objects")
    def restore_selected(
        self, request: HttpRequest, queryset: QuerySet[Any]
    ) -> None:
        count: int = queryset.filter(deleted_at__isnull=False).update(
            deleted_at=None
        )
        self.message_user(request, f"Restored: {count}", messages.SUCCESS)
