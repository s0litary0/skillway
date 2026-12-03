from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.attempts.views import AttemptAnswerViewSet, AttemptViewSet

router = DefaultRouter(trailing_slash=False)
router.register("attempts", AttemptViewSet, basename="attempt")
router.register("answers", AttemptAnswerViewSet, basename="attempt-answer")

urlpatterns = [path("v1/", include(router.urls))]