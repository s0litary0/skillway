from django.urls import path, include

from rest_framework.routers import DefaultRouter

from apps.lessons.views import LessonViewSet


router = DefaultRouter(trailing_slash=False)
router.register(
    prefix="lessons",
    viewset=LessonViewSet,
    basename="lesson"
)


urlpatterns = [
    path("v1/", include(router.urls))
]