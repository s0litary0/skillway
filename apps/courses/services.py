from django.core.cache import cache
from django.db.models import Count, Q

from apps.courses.models import Course


CATEGORIES_CACHE_KEY: str = "categories:list"
CATEGORIES_CACHE_TIMEOUT: int = 60 * 5

POPULAR_COURSES_CACHE_KEY: str = "courses:popular_ids"
POPULAR_COURSES_CACHE_TIMEOUT: int = 60 * 30
POPULAR_COURSES_LIMIT: int = 10

SIMILAR_COURSES_CACHE_KEY: str = "courses:similar:{course_id}"
SIMILAR_COURSES_CACHE_TIMEOUT: int = 60 * 10
SIMILAR_COURSES_LIMIT: int = 6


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


def get_similar_courses_ids(course: Course) -> list[int]:
    """IDS of the courses with the same categories (the most similar firs)"""

    category_ids: list[int] = list(course.categories.values_list("id", flat=True))
    if not category_ids:
        return []

    return list(
        Course.objects.filter(
            deleted_at__isnull=True, categories__in=category_ids
        )
        .exclude(pk=course.pk)
        .annotate(
            shared_categories=Count(
                "categories",
                filter=Q(categories__in=category_ids),
                distinct=True,
            ),
            students_count=Count(
                "enrollments",
                filter=Q(enrollments__deleted_at__isnull=True),
                distinct=True,
            ),
        )
        .order_by("-shared_categories", "-students_count", "-id")
        .values_list("id", flat=True)[:SIMILAR_COURSES_LIMIT]
    )


def get_similar_courses_ids_cached(course: Course) -> list[int]:
    """Similar courses ids from the redis, count them if there is no cache"""

    key: str = SIMILAR_COURSES_CACHE_KEY.format(course_id=course.pk)
    similar_ids: list[int] | None = cache.get(key)
    if similar_ids is None:
        similar_ids = get_similar_courses_ids(course)
        cache.set(key, similar_ids, SIMILAR_COURSES_CACHE_TIMEOUT)
    return similar_ids


def clear_similar_courses_cache(course_id: int) -> None:
    """Remove the cached similar courses of the course"""

    cache.delete(SIMILAR_COURSES_CACHE_KEY.format(course_id=course_id))
