from email import message

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.core.management import call_command
from django.utils import translation
from django.utils.translation import gettext as _

@shared_task(name="auths.send_welcome_email")
def send_welcome_email(email: str, language: str) -> None:
    with translation.override(language):
        send_mail(
            subject=("Welcome to Skillway!"),
            message=("Your account has been created succesfully!"),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )

@shared_task(name="auths.flush_expired_tokens")
def flush_expired_tokens() -> None:
    call_command("flushexpiredtokens")