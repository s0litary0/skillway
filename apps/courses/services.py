from django.core.cache import cache
from django.db.models import Count, Q

from apps.courses.models import Course


CATEGORIES_CACHE_KEY: str = "categories:list"
CATEGORIES_CACHE_TIMEOUT: int = 60 * 5

POPULAR_COURSES_CACHE_KEY: str = "courses:popular_ids"
POPULAR_COURSES_CACHE_TIMEOUT: int = 60 * 30
POPULAR_COURSES_LIMIT: int = 10


def get_popular_courses_ids() -> list[int]:
    """IDS of the top courses by the num of students"""

    return list(
        Course.objects.filter(deleted_at__isnull=True)
        .annotate(
            students_count=Count(
                "enrollments",
                filter=Q(enrollments__deleted_at__isnull=True),
                distinct=True,
            )
        )
        .order_by("-students_count", "-id")
        .values_list("id", flat=True)[:POPULAR_COURSES_LIMIT]
    )


def refresh_popular_courses_cache() -> list[int]:
    """Count the popular courses and save them in the redis"""

    popular_ids: list[int] = get_popular_courses_ids()
    cache.set(
        POPULAR_COURSES_CACHE_KEY, popular_ids, POPULAR_COURSES_CACHE_TIMEOUT
    )
    return popular_ids



