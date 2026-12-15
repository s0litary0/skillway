from typing import Any

from django.core.cache import cache
from django.db.models import Count, Q, Avg

from apps.courses.models import Course
from apps.enrollments.models import Enrollment

CATEGORIES_CACHE_KEY: str = "categories:list"
CATEGORIES_CACHE_TIMEOUT: int = 60 * 5

POPULAR_COURSES_CACHE_KEY: str = "courses:popular_ids"
POPULAR_COURSES_CACHE_TIMEOUT: int = 60 * 30
POPULAR_COURSES_LIMIT: int = 10

SIMILAR_COURSES_CACHE_KEY: str = "courses:similar:{course_id}"
SIMILAR_COURSES_CACHE_TIMEOUT: int = 60 * 10
SIMILAR_COURSES_LIMIT: int = 6

STATS_CACHE_KEY: str = "courses:stats:{course_id}"
STATS_CACHE_TIMEOUT: int = 60 * 5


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

    category_ids: list[int] = list(
        course.categories.values_list("id", flat=True)
    )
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


def get_course_stats(course: Course) -> dict[str, Any]:
    """Statistics of the course for its author (heavy queries)"""

    enrollments_stats: dict[str, Any] = course.enrollments.filter(
        deleted_at__isnull=True
    ).aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status=Enrollment.Status.ACTIVE)),
        completed=Count("id", filter=Q(status=Enrollment.Status.COMPLETED)),
        dropped=Count("id", filter=Q(status=Enrollment.Status.DROPPED)),
        avg_progress=Avg("progress"),
    )

    reviews = course.reviews.filter(deleted_at__isnull=True)
    reviews_stats: dict[str, Any] = reviews.aggregate(
        total=Count("id"), avg_rating=Avg("rating")
    )

    # how many reviews have
    rating_distribution: dict[str, int] = {
        str(star): 0 for star in range(1, 6)
    }
    for row in reviews.values("rating").annotate(count=Count("id")):
        rating_distribution[str(row["rating"])] = row["count"]

    students: int = enrollments_stats["total"]
    avg_rating: float | None = reviews_stats["avg_rating"]

    return {
        "course_id": course.pk,
        "students_count": students,
        "enrollments": {
            "active": enrollments_stats["active"],
            "completed": enrollments_stats["completed"],
            "dropped": enrollments_stats["dropped"],
        },
        "completion_rate": (
            round(enrollments_stats["completed"] / students * 100, 1)
            if students
            else 0.0
        ),
        "avg_progress": round(enrollments_stats["avg_progress"] or 0, 1),
        "reviews_count": reviews_stats["total"],
        "avg_rating": round(avg_rating, 1) if avg_rating is not None else None,
        "rating_distribution": rating_distribution,
    }


def get_course_stats_cached(course: Course) -> dict[str, Any]:
    """Course statistics from redis, count them if there is no cache"""

    key: str = STATS_CACHE_KEY.format(course_id=course.pk)
    stats: dict[str, Any] | None = cache.get(key)
    if stats is None:
        stats = get_course_stats(course)
        cache.set(key, stats, STATS_CACHE_TIMEOUT)
    return stats
