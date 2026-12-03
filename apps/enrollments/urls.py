from django.urls import include, path

from rest_framework.routers import DefaultRouter

from apps.enrollments.views import (
    EnrollmentViewSet,
    LessonBlockProgressViewSet,
    LessonProgressViewSet,
)

# router makes all the urls for us
router = DefaultRouter(trailing_slash=False)
router.register(
    prefix="enrollments",
    viewset=EnrollmentViewSet,
    basename="enrollment",
)
router.register(
    prefix="lesson-progress",
    viewset=LessonProgressViewSet,
    basename="lesson-progress",
)
router.register(
    prefix="block-progress",
    viewset=LessonBlockProgressViewSet,
    basename="block-progress",
)

urlpatterns = [
    path("v1/", include(router.urls)),  # api version
]
