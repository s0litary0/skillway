from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/courses/", include("apps.courses.urls")),
    path("api/lessons/", include("apps.lessons.urls")),
    path("api/enrollments/", include("apps.enrollments.urls")),
    path("api/attempts/", include("apps.attempts.urls")),
    path("api/auths/v1/", include("apps.auths.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
