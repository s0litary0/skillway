from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.core.management import call_command
from django.utils import translation
from django.utils.translation import gettext as _

from apps.auths.services import OTP_TTL_SECONDS


@shared_task(name="auths.send_welcome_email")
def send_welcome_email(email: str, language: str) -> None:
    with translation.override(language):
        send_mail(
            subject=_("Welcome to Skillway!"),
            message=_("Your account has been created successfully."),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )


@shared_task(name="auths.send_password_reset_code")
def send_password_reset_code(email: str, code: str, language: str) -> None:
    with translation.override(language):
        send_mail(
            subject=_("Skillway password reset"),
            message=_(
                "Your code: %(code)s. It is valid for %(minutes)d minutes."
            ) % {"code": code, "minutes": OTP_TTL_SECONDS // 60},
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )


@shared_task(name="auths.flush_expired_tokens")
def flush_expired_tokens() -> None:
    call_command("flushexpiredtokens")