from django.urls import path, include

from rest_framework.routers import DefaultRouter

from apps.lessons.models import (
    Lesson
)

router = DefaultRouter(trailing_slash=False)


urlpatterns = [
    path("v1/", include(router.urls))
]