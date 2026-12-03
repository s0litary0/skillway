from django.urls import path, include

from rest_framework.routers import DefaultRouter

from apps.lessons.views import LessonViewSet, LessonBlockViewSet


router = DefaultRouter(trailing_slash=False)
router.register(
    prefix="lessons",
    viewset=LessonViewSet,
    basename="lesson"
)
router.register(
    prefix="lesson-blocks",
    viewset=LessonBlockViewSet,
    basename="lesson-block"
)


urlpatterns = [
    path("v1/", include(router.urls))
]