from django.urls import path, include

from rest_framework.routers import DefaultRouter

from apps.courses.views import CategoryViewSet, CourseViewSet, ReviewViewSet

router = DefaultRouter(trailing_slash=False)
router.register(
    prefix="categories", viewset=CategoryViewSet, basename="category"
)
router.register(prefix="courses", viewset=CourseViewSet, basename="course")
router.register(prefix="reviews", viewset=ReviewViewSet, basename="review")


urlpatterns = [
    path("v1/", include(router.urls)),
]
