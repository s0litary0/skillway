from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db.models import (
    BooleanField,
    CharField,
    EmailField,
    ImageField,
    Index,
    TextField,
    TextChoices
)
from django.utils import timezone as django_timezone
from django.utils.translation import gettext_lazy as _

from apps.abstracts.models import AbstractBaseModel
# Create your models here.
class UserManager(BaseUserManager["User"]):

    use_in_migrations = True

    def _create_user(self,
                     email: str,
                     password: str | None,
                     **extra_fields: Any) -> "User":
        if not email:
            raise ValueError(_("The email must be set."))
        email = self.normalize_email(email).lower()
        user: User = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self,
                    email: str,
                    password: str | None = None,
                    **extra_fields: Any
                    ) -> "User":
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.TEACHER)

        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff = True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser = True"))

        return self._create_user(email, password, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin, AbstractBaseModel):
    
    EMAIL_MAX_LENGTH = 254
    NAME_MAX_LENGTH = 150
    ROLE_MAX_LENGTH = 30


    class Role(TextChoices):
        """Text choice for role field"""
        STUDENT = "student", _("Student")
        TEACHER = "teacher", _("Teacher")

    email = EmailField(
        verbose_name=_("email"),
        max_length=EMAIL_MAX_LENGTH,
        unique=True,
        help_text=_("Used to log in. Stored in lowercase."),
        error_messages={
            "unique": _("A user with this email already exists."),
        },
    )
    first_name = CharField(
        verbose_name=_("first name"),
        max_length=NAME_MAX_LENGTH,
        blank=True,
    )
    last_name = CharField(
        verbose_name=_("last name"),
        max_length=NAME_MAX_LENGTH,
        blank=True,
    )
    avatar = ImageField(
        verbose_name=_("avatar"),
        upload_to="photos/users/",
        blank=True,
        null=True,
    )
    bio = TextField(
        verbose_name=_("bio"),
        blank=True,
        help_text=_("Short information about the user."),
    )
    is_active = BooleanField(
        verbose_name=_("active"),
        default=True,
        help_text=_("Unselect this instead of deleting the account."),
    )
    is_staff = BooleanField(
        verbose_name=_("staff status"),
        default=False,
        help_text=_("Designates whether the user can log into the admin site."),
    )
    role = CharField(
        verbose_name=_("role"),
        max_length=ROLE_MAX_LENGTH,
        choices=Role.choices,
        default=Role.STUDENT,
        db_index=True,
    )

    objects = UserManager()

    EMAIL_FIELD = "email"
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        ordering = ["-created_at"]
        indexes = [
            Index(
            fields=["is_active", "-created_at"],
            name="auths_user_active_created_idx",
            ),
        ]
    def __str__(self) -> str:
        return self.email

    def get_full_name(self) -> str:
        full_name = f"{self.first_name} {self.last_name}".strip()
        return full_name or self.email

    def get_short_name(self) -> str:
        return self.first_name or self.email


    def delete(  # type: ignore[override]
        self,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """Soft delete: deactivate the account instead of removing it."""
        self.is_active = False
        self.deleted_at = django_timezone.now()
        self.save(update_fields=["is_active", "deleted_at"])
