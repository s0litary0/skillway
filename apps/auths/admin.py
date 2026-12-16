from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm
from django.db.models import Count, Q, QuerySet
from django.http import HttpRequest
from django.utils import timezone as django_timezone
from django.utils.translation import gettext_lazy as _

from apps.abstracts.filters import IsDeletedFilter

from apps.auths.models import User


class UserCreateform(AdminUserCreationForm):
    """Form for creating a user in the admin panel."""

    class Meta:
        model = User
        fields = ("email", "role")

    def clean_email(self) -> str:
        return self.cleaned_data["email"].lower()

class UserEditForm(UserChangeForm):
    """Form for editing a user in the admin panel."""


    class Meta:
        model = User
        fields = "__all__"

    def clean_email(self) -> str:
        return self.cleaned_data["email"].lower()


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Admin panel configuration for the custom user."""

    form = UserEditForm
    add_form = UserCreateform
    list_display =(
        "id",
        "email",
        "first_name",
        "last_name",
        "is_staff",
        "is_active",
        "created_at",
        "role",
        "deleted_at",
    )
    list_display_links = ("id", "email")
    list_editable = ("role",)
    list_filter = (
        "role",
        "is_staff",
        "is_superuser",
        "is_active",
        IsDeletedFilter
    )
    search_fields = ("email", "first_name", "last_name")
    ordering = ("-created_at",)
    readonly_fields = ("last_login", "created_at", "deleted_at")

    fieldsets = (
        (_("General"), {"fields": ("email", "password")}),
        (
            _("Profile"),
            {"fields": ("first_name", "last_name", "avatar", "bio", "role")},
        ),
        (
            _("Permissions"),
            {
                "classes": ("collapse",),
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        (
            _("Timestamps"),
            {"fields": ("last_login", "created_at", "deleted_at")},
        ),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "role",
                    "usable_password",
                    "password1",
                    "password2",
                ),
            },
        ),
    )

    def get_queryset(self, request: HttpRequest) -> QuerySet[User]:
        return (
            super()
            .get_queryset(request)
            .annotate(
                courses_count=Count(
                    "courses",
                    filter=Q(courses__deleted_at__isnull=True),
                    distinct=True,
                ),
            )
        )

    @admin.display(description=_("full name"))
    def full_name(self, obj: User) -> str:
        return obj.get_full_name()

    @admin.display(description=_("courses"), ordering="courses_count")
    def courses_count(self, obj: User) -> int:
        return obj.courses_count  # type: ignore[attr-defined]

    @admin.action(description=_("Make selected users teachers"))
    def make_teachers(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        updated = queryset.update(role=User.Role.TEACHER)
        self.message_user(request, _("Users updated: %(count)d") % {"count": updated})

    @admin.action(description=_("Make selected users students"))
    def make_students(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        updated = queryset.update(role=User.Role.STUDENT)
        self.message_user(request, _("Users updated: %(count)d") % {"count": updated})

    @admin.action(description=_("Deactivate selected users"))
    def deactivate_users(
            self,
            request: HttpRequest,
            queryset: QuerySet[User],
    ) -> None:
        updated = queryset.filter(is_active=True).update(
            is_active=False,
            deleted_at=django_timezone.now(),
        )
        self.message_user(request, _("Users updated: %(count)d") % {"count": updated})