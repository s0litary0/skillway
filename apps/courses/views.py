from typing import Any

from django.core.cache import cache
from django.db.models import Avg, Count, Q

from rest_framework.viewsets import ViewSet
from rest_framework.decorators import action
from rest_framework.request import Request as DRFRequest
from rest_framework.response import Response as DRFResponse
from rest_framework.permissions import (
    AllowAny,
    BasePermission,
    IsAuthenticated,
)
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
)

from apps.abstracts.mixins import DRFResponseMixin
from apps.abstracts.paginators import DefaultPagination
from apps.abstracts.decorators import (
    validate_serializer_data,
    find_queryset_object_by_query_pk,
    throttle,
)
from apps.courses import services
from apps.courses.tasks import (
    notify_author_about_review,
    notify_students_course_updated,
)
from apps.courses.models import Category, Course, Review
from apps.courses.permissions import IsStaffOrReadOnly, IsAuthorOrStaff
from apps.courses.serializers.categories import (
    CategoryListSerializer,
    CategoryDetailSerializer,
    CategoryCreateSerializer,
    CategoryUpdateSerializer,
)
from apps.courses.serializers.courses import (
    CourseListFiltersSerializer,
    CourseListSerializer,
    CourseDetailSerializer,
    CourseCreateSerializer,
    CourseUpdateSerializer,
    CourseStatsSerializer,
)
from apps.courses.serializers.reviews import (
    ReviewListFiltersSerializer,
    ReviewListSerializer,
    ReviewDetailSerializer,
    ReviewCreateSerializer,
    ReviewUpdateSerializer,
)

from django.utils.translation import gettext_lazy as _


class CategoryViewSet(DRFResponseMixin, ViewSet):
    """Category ViewSet: everybody reads, only staff changes"""

    queryset = Category.objects.filter(deleted_at__isnull=True)
    permission_classes = (IsStaffOrReadOnly,)

    def list(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """list all categories"""

        data = cache.get(services.CATEGORIES_CACHE_KEY)
        if data is None:
            categories = self.queryset.order_by("name")
            data = CategoryListSerializer(categories, many=True).data
            cache.set(
                services.CATEGORIES_CACHE_KEY,
                data,
                services.CATEGORIES_CACHE_TIMEOUT,
            )
        return DRFResponse(data=data, status=HTTP_200_OK)

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Category")
    )
    def retrieve(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Get the category by id"""

        return self.get_drf_response(
            request=request,
            data=kwargs["object"],
            serializer_class=CategoryDetailSerializer,
        )

    @throttle(rate="10/m")
    @validate_serializer_data(serializer_class=CategoryCreateSerializer)
    def create(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Create a new category (staff only)"""

        serializer: CategoryCreateSerializer = kwargs["serializer"]
        new_category: Category = serializer.save()
        cache.delete(services.CATEGORIES_CACHE_KEY)

        return self.get_drf_response(
            request=request,
            data=new_category,
            serializer_class=CategoryDetailSerializer,
            status_code=HTTP_201_CREATED,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Category")
    )
    @validate_serializer_data(serializer_class=CategoryUpdateSerializer)
    def partial_update(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Update the category (staff only)"""

        self.check_object_permissions(request=request, obj=kwargs["object"])
        serializer: CategoryUpdateSerializer = kwargs["serializer"]
        updated_category: Category = serializer.save()
        cache.delete(services.CATEGORIES_CACHE_KEY)

        return self.get_drf_response(
            request=request,
            data=updated_category,
            serializer_class=CategoryDetailSerializer,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Category")
    )
    def destroy(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Delete the category (staff only)"""

        found_category: Category = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_category)
        found_category.delete()
        cache.delete(services.CATEGORIES_CACHE_KEY)

        return DRFResponse(status=HTTP_204_NO_CONTENT)


class CourseViewSet(DRFResponseMixin, ViewSet):
    """Course ViewSet for handling course-related actions"""

    queryset = (
        Course.objects.filter(deleted_at__isnull=True)
        .select_related("author")
        .prefetch_related("categories")
        .annotate(
            students_count=Count(
                "enrollments",
                filter=Q(enrollments__deleted_at__isnull=True),
                distinct=True,
            ),
            reviews_count=Count(
                "reviews",
                filter=Q(reviews__deleted_at__isnull=True),
                distinct=True,
            ),
            avg_rating=Avg(
                "reviews__rating", filter=Q(reviews__deleted_at__isnull=True)
            ),
        )
    )
    pagination_class = DefaultPagination

    ORDERING_MAP: dict[str, str] = {
        "newest": "-created_at",
        "oldest": "created_at",
        "popular": "-students_count",
        "rating": "-avg_rating",
    }

    def get_permissions(self) -> list[BasePermission]:
        """Permissions for the actions"""

        permission_classes: list[type[BasePermission]]

        if self.action in [
            "list",
            "retrieve",
            "reviews",
            "popular",
            "similar",
        ]:
            permission_classes = [AllowAny]
        elif self.action in ["partial_update", "destroy", "stats"]:
            permission_classes = [IsAuthenticated, IsAuthorOrStaff]
        else:
            permission_classes = [IsAuthenticated]

        return [permission() for permission in permission_classes]

    @validate_serializer_data(serializer_class=CourseListFiltersSerializer)
    def list(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """
        List courses, 10 per page.
        Filters: ?search=<text> ?category=<id> ?author=<id>
        Ordering: ?ordering=newest|oldest|popular|rating
        """

        query_params: dict[str, Any] = kwargs["validated_data"]
        courses = self.queryset

        search: str | None = query_params.get("search")
        if search:
            courses = courses.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )
        if "category" in query_params:
            courses = courses.filter(categories__id=query_params["category"])
        if "author" in query_params:
            courses = courses.filter(author_id=query_params["author"])

        courses = courses.order_by(
            self.ORDERING_MAP[query_params["ordering"]], "-id"
        )

        return self.get_drf_response(
            request=request,
            data=courses,
            serializer_class=CourseListSerializer,
            many=True,
            paginator=self.pagination_class(),
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Course")
    )
    def retrieve(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Get the course by id"""

        return self.get_drf_response(
            request=request,
            data=kwargs["object"],
            serializer_class=CourseDetailSerializer,
        )

    @throttle(rate="10/m")
    @validate_serializer_data(serializer_class=CourseCreateSerializer)
    def create(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Create a new course, the current user becomes the author"""

        serializer: CourseCreateSerializer = kwargs["serializer"]
        new_course: Course = serializer.save(author=request.user)

        return self.get_drf_response(
            request=request,
            data=self.queryset.get(pk=new_course.pk),
            serializer_class=CourseDetailSerializer,
            status_code=HTTP_201_CREATED,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Course")
    )
    @validate_serializer_data(serializer_class=CourseUpdateSerializer)
    def partial_update(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Partially update the course (only author or staff)"""

        found_course: Course = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_course)
        serializer: CourseUpdateSerializer = kwargs["serializer"]
        serializer.save()
        services.clear_similar_courses_cache(found_course.pk)
        notify_students_course_updated.delay(found_course.pk)

        return self.get_drf_response(
            request=request,
            data=self.queryset.get(pk=found_course.pk),
            serializer_class=CourseDetailSerializer,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Course")
    )
    def destroy(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Delete the course (only author or staff)"""

        found_course: Course = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_course)
        found_course.delete()
        cache.delete(services.POPULAR_COURSES_CACHE_KEY)
        services.clear_similar_courses_cache(found_course.pk)

        return DRFResponse(status=HTTP_204_NO_CONTENT)

    @action(methods=("GET",), detail=False, url_path="my", url_name="my")
    def my(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Courses which were created by me"""

        return self.get_drf_response(
            request=request,
            data=self.queryset.filter(author_id=request.user.pk).order_by(
                "-created_at"
            ),
            serializer_class=CourseListSerializer,
            many=True,
            paginator=self.pagination_class(),
        )

    @action(
        methods=("GET",), detail=False, url_path="popular", url_name="popular"
    )
    def popular(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Top 10 courses by the number of students"""

        popular_ids: list[int] | None = cache.get(
            services.POPULAR_COURSES_CACHE_KEY
        )
        if popular_ids is None:
            popular_ids = services.refresh_popular_courses_cache()

        courses_by_id: dict[int, Course] = {
            course.id: course
            for course in self.queryset.filter(id__in=popular_ids)
        }
        top_courses: list[Course] = [
            courses_by_id[course_id]
            for course_id in popular_ids
            if course_id in courses_by_id
        ]

        return self.get_drf_response(
            request=request,
            data=top_courses,
            serializer_class=CourseListSerializer,
            many=True,
        )

    @action(
        methods=("GET",), detail=True, url_path="similar", url_name="similar"
    )
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Course")
    )
    def similar(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Courses with the same categories (the ids are cached in Redis)"""

        found_course: Course = kwargs["object"]
        similar_ids: list[int] = services.get_similar_courses_ids_cached(
            found_course
        )

        courses_by_id: dict[int, Course] = {
            course.id: course
            for course in self.queryset.filter(id__in=similar_ids)
        }
        similar_courses: list[Course] = [
            courses_by_id[course_id]
            for course_id in similar_ids
            if course_id in courses_by_id
        ]

        return self.get_drf_response(
            request=request,
            data=similar_courses,
            serializer_class=CourseListSerializer,
            many=True,
        )

    @action(methods=("GET",), detail=True, url_path="stats", url_name="stats")
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Course")
    )
    def stats(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Course statistics (only author or staff, cached in Redis)"""

        found_course: Course = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_course)

        return self.get_drf_response(
            request=request,
            data=services.get_course_stats_cached(found_course),
            serializer_class=CourseStatsSerializer,
        )

    @action(
        methods=("GET",), detail=True, url_path="reviews", url_name="reviews"
    )
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Course")
    )
    def reviews(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Reviews of the course, newest first"""

        found_course: Course = kwargs["object"]
        course_reviews = (
            Review.objects.filter(course=found_course, deleted_at__isnull=True)
            .select_related("author")
            .order_by("-created_at")
        )

        return self.get_drf_response(
            request=request,
            data=course_reviews,
            serializer_class=ReviewListSerializer,
            many=True,
            paginator=self.pagination_class(),
        )


class ReviewViewSet(DRFResponseMixin, ViewSet):
    """Review ViewSet for handling review-related actions"""

    queryset = Review.objects.filter(deleted_at__isnull=True).select_related(
        "author"
    )
    pagination_class = DefaultPagination

    def get_permissions(self) -> list[BasePermission]:
        """Permissions for the actions"""

        permission_classes: list[type[BasePermission]]

        if self.action in ["list", "retrieve"]:
            permission_classes = [AllowAny]
        elif self.action in ["partial_update", "destroy"]:
            permission_classes = [IsAuthenticated, IsAuthorOrStaff]
        else:
            permission_classes = [IsAuthenticated]

        return [permission() for permission in permission_classes]

    @validate_serializer_data(serializer_class=ReviewListFiltersSerializer)
    def list(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """List reviews. ?course=<id> ?rating=<1-5>"""

        query_params: dict[str, Any] = kwargs["validated_data"]
        reviews = self.queryset

        if "course" in query_params:
            reviews = reviews.filter(course_id=query_params["course"])
        if "rating" in query_params:
            reviews = reviews.filter(rating=query_params["rating"])

        return self.get_drf_response(
            request=request,
            data=reviews.order_by("-created_at"),
            serializer_class=ReviewListSerializer,
            many=True,
            paginator=self.pagination_class(),
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Review")
    )
    def retrieve(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Get the review by id"""

        return self.get_drf_response(
            request=request,
            data=kwargs["object"],
            serializer_class=ReviewDetailSerializer,
        )

    @throttle(rate="5/m")
    @validate_serializer_data(serializer_class=ReviewCreateSerializer)
    def create(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Leave a review (only students of the course, one per course)"""

        serializer: ReviewCreateSerializer = kwargs["serializer"]
        new_review: Review = serializer.save(author=request.user)
        notify_author_about_review.delay(new_review.pk)

        return self.get_drf_response(
            request=request,
            data=new_review,
            serializer_class=ReviewDetailSerializer,
            status_code=HTTP_201_CREATED,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Review")
    )
    @validate_serializer_data(serializer_class=ReviewUpdateSerializer)
    def partial_update(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Partially update the review (only author or staff)"""

        found_review: Review = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_review)
        serializer: ReviewUpdateSerializer = kwargs["serializer"]
        updated_review: Review = serializer.save()

        return self.get_drf_response(
            request=request,
            data=updated_review,
            serializer_class=ReviewDetailSerializer,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=_("Review")
    )
    def destroy(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Delete the review (only author or staff)"""

        found_review: Review = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_review)
        found_review.delete()

        return DRFResponse(status=HTTP_204_NO_CONTENT)
