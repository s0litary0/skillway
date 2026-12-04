import os

from celery import Celery
from celery.schedules import crontab

from settings.conf import ENV_ID

assert ENV_ID, "ENV_ID is not set. Please set the ENV_ID environment variable."
os.environ.setdefault("DJANGO_SETTINGS_MODULE", f"settings.env.{ENV_ID}")

app = Celery("settings")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "refresh-popular-courses-every-10-minutes": {
        "task": "courses.refresh_popular_courses_cache",
        "schedule": crontab(minute="*/10"),
    },
    "remind-inactive-students-every-day": {
        "task": "enrollments.remind_inactive_students",
        "schedule": crontab(hour=9, minute=0),  # every day at 09:00 UTC
    },
    "auths-flush-expired-tokens-daily":{
        "task": "auths.flush_expired_tokens",
        "schedule": crontab(hour=0, minute=0),
    },
    "close-stale-attempts-hourly": {
        "task": "attempts.close_stale_attempts",
        "schedule": crontab(minute=0),
    },
    "delete_exported_lessons-daily": {
        "task": "delete_exported_lessons",
        "schedule": crontab(hour=0, minute=0)
        # "schedule": crontab(minute="*/1"),
    }
}