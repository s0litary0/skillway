from typing import Any, Type

from django.db.models import Prefetch, Q
from django.core.cache import cache

from rest_framework.viewsets import ViewSet
from rest_framework.request import Request as DRFRequest
from rest_framework.response import Response as DRFResponse
from rest_framework.decorators import action
from rest_framework.permissions import (
    IsAdminUser,
    BasePermission,
)
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_202_ACCEPTED,
    HTTP_204_NO_CONTENT,
    HTTP_400_BAD_REQUEST,
)

from apps.abstracts.mixins import DRFResponseMixin
from apps.abstracts.decorators import (
    validate_serializer_data,
    find_queryset_object_by_query_pk,
    throttle,
)
from apps.abstracts.paginators import DefaultPagination
from apps.lessons.serializers.lessons import (
    LessonListSerializer,
    LessonListFiltersSerializer,
    LessonDetailSerializer,
    LessonCreateSerializer,
    LessonUpdateSerializer,
)
from apps.lessons.serializers.lesson_blocks import (
    LessonBlockListSerializer,
    LessonBlockCreateSerializer,
    LessonBlockDetailSerializer,
    LessonBlockUpdateSerializer,
)
from apps.lessons.permissions import IsLessonCompletedOrStaff, IsLessonOwner, IsTeacher
from apps.lessons.models import Lesson, LessonBlock
from apps.auths.models import User
from apps.lessons.tasks import export_lesson_to_markdown


LESSONS_CACHE_KEY: str = "lessons:list"
LESSONS_CACHE_TIMEOUT: int = 60 * 5  # 5 minutes


class LessonViewSet(DRFResponseMixin, ViewSet):
    """Lessons ViewSet for handling lessons-related actions"""

    queryset = Lesson.objects.prefetch_related(
        Prefetch("blocks", queryset=LessonBlock.objects.filter(deleted_at__isnull=True))
    ).filter(deleted_at__isnull=True)

    pagination_class = DefaultPagination

    def get_permissions(self) -> list[BasePermission]:
        """Get permission classes for current action"""

        if self.action == "list":
            return [IsAdminUser()]
        elif self.action in ["retrieve"]:
            return [p() for p in [IsLessonCompletedOrStaff | IsLessonOwner]]
        elif self.action in ["create"]:
            return [IsTeacher()]
        elif self.action in ["blocks"]:
            if self.request.method == "POST":
                return [IsTeacher(), IsLessonOwner()]
            else:
                return [p() for p in [IsLessonCompletedOrStaff | IsLessonOwner]]
        else:
            return [IsTeacher(), IsLessonOwner()]

    @throttle(rate="5/m")
    @validate_serializer_data(serializer_class=LessonListFiltersSerializer)
    def list(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """List all lessons"""

        query_params: dict[str, Any] = kwargs["validated_data"]
        filters: Q = Q()

        name = query_params["name"]
        if name:
            filters &= Q(name__iexact=name)

        course = query_params["course"]
        if course:
            filters &= Q(course__name__iexact=course)

        if not filters:
            cached_response = cache.get(key=LESSONS_CACHE_KEY)
            if cached_response is not None:
                return DRFResponse(data=cached_response, status=HTTP_200_OK)

        lessons = self.queryset.filter(filters).order_by("-created_at")
        response: DRFResponse = self.get_drf_response(
            request=request,
            data=lessons,
            serializer_class=LessonListSerializer,
            many=True,
            status_code=HTTP_200_OK,
        )
        if not filters:
            cache.set(
                key=LESSONS_CACHE_KEY,
                value=response.data,
                timeout=LESSONS_CACHE_TIMEOUT,
            )

        return response

    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="Lesson")
    def retrieve(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """Retrive lesson for enrolled user by id"""

        found_lesson: Lesson = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_lesson)

        show_answers = self._should_show_answers(user=request.user, lesson=found_lesson)
        serializer_context = {
            "request": request,
            "view": self,
            "show_answers": show_answers,
        }

        return self.get_drf_response(
            request=request,
            data=found_lesson,
            serializer_class=LessonDetailSerializer,
            serializer_context=serializer_context,
            status_code=HTTP_200_OK,
        )

    @throttle(rate="5/m")
    @validate_serializer_data(serializer_class=LessonCreateSerializer)
    def create(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """Create a new lesson instance"""

        serializer: LessonCreateSerializer = kwargs["serializer"]

        new_lesson: Lesson = serializer.save()
        cache.delete(LESSONS_CACHE_KEY)

        return self.get_drf_response(
            request=request,
            data=new_lesson,
            serializer_class=LessonDetailSerializer,
            status_code=HTTP_201_CREATED,
        )

    @throttle(rate="5/m")
    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="Lesson")
    @validate_serializer_data(serializer_class=LessonUpdateSerializer)
    def partial_update(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Partialy update a lesson by it's id"""

        found_lesson: Lesson = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_lesson)
        serializer: LessonUpdateSerializer = kwargs["serializer"]
        serializer.save()
        cache.delete(LESSONS_CACHE_KEY)

        return DRFResponse(serializer.data, status=HTTP_200_OK)

    @throttle(rate="5/m")
    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="Lesson")
    def destroy(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """Delete a lesson by it's id"""

        found_lesson: Lesson = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_lesson)
        found_lesson.delete()
        cache.delete(LESSONS_CACHE_KEY)

        return DRFResponse(status=HTTP_204_NO_CONTENT)

    @action(
        methods=(
            "GET",
            "POST",
        ),
        detail=True,
        url_path="blocks",
        url_name="blocks",
    )
    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="Lesson")
    def blocks(
        self, request: DRFRequest, pk: int, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Handle lesson blocks-related requests"""

        found_lesson: Lesson = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_lesson)

        blocks = found_lesson.blocks.filter(deleted_at__isnull=True).order_by("order")

        show_answers: bool = self._should_show_answers(
            user=request.user, lesson=found_lesson
        )
        serializer_context: dict[str, Any] = {
            "request": request,
            "view": self,
            "show_answers": show_answers,
        }

        if request.method == "GET":
            return self.get_drf_response(
                request=request,
                data=blocks,
                serializer_class=LessonBlockListSerializer,
                serializer_context=serializer_context,
                many=True,
                status_code=HTTP_200_OK,
            )

        serializer = LessonBlockCreateSerializer(
            data=request.data,
            context={"request": request, "view": self, "lesson": found_lesson},
        )

        if serializer.is_valid():
            new_block: LessonBlock = serializer.save(lesson=found_lesson)
            cache.delete(LESSONS_CACHE_KEY)
            return self.get_drf_response(
                request=request,
                data=new_block,
                serializer_class=LessonBlockDetailSerializer,
                status_code=HTTP_201_CREATED,
            )

        return DRFResponse(data=serializer.errors, status=HTTP_400_BAD_REQUEST)

    def _should_show_answers(self, user: User, lesson: Lesson) -> bool:
        """Returns True if user completed lesson or is lesson author or staff"""

        permissions: list[Type[BasePermission]] = [
            IsLessonCompletedOrStaff,
            IsLessonOwner,
        ]

        for permission_class in permissions:
            permission = permission_class()
            if permission.has_permission(
                request=self.request, view=self
            ) and permission.has_object_permission(
                request=self.request, view=self, obj=lesson
            ):
                return True
        return False

    @throttle(rate="5/m")
    @action(
        methods=("GET",),
        detail=True,
        url_path="export",
        url_name="export",
        permission_classes=[IsTeacher, IsLessonOwner],
    )
    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="Lesson")
    def export(
        self, request: DRFRequest, pk: int, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Handle lesson export"""

        found_lesson: Lesson = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_lesson)

        export_lesson_to_markdown.delay(lesson_id=found_lesson.pk)

        return DRFResponse(status=HTTP_202_ACCEPTED)


class LessonBlockViewSet(DRFResponseMixin, ViewSet):
    """Lessons ViewSet for handling lesson-block-related actions"""

    queryset = LessonBlock.objects.filter(deleted_at__isnull=True)
    pagination_class = DefaultPagination

    def get_permissions(self) -> list[BasePermission]:
        """Get permission classes for current action"""

        return [IsAdminUser()]
        # return [AllowAny()]

    @throttle(rate="5/m")
    def list(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """List all lesson blocks"""

        lesson_blocks = self.queryset.all().order_by("-created_at")

        return self.get_drf_response(
            request=request,
            data=lesson_blocks,
            serializer_class=LessonBlockListSerializer,
            many=True,
            paginator=self.pagination_class(),
            status_code=HTTP_200_OK,
        )

    @throttle(rate="5/m")
    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="LessonBlock")
    def retrieve(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """Retrive lesson block for enrolled user by id"""

        found_lesson_block: LessonBlock = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_lesson_block)

        return self.get_drf_response(
            request=request,
            data=found_lesson_block,
            serializer_class=LessonBlockDetailSerializer,
            status_code=HTTP_200_OK,
        )

    @throttle(rate="5/m")
    @validate_serializer_data(serializer_class=LessonBlockCreateSerializer)
    def create(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """Create a new lesson block instance"""

        serializer: LessonBlockCreateSerializer = kwargs["serializer"]
        new_lesson_block: LessonBlock = serializer.save()
        cache.delete(LESSONS_CACHE_KEY)

        return self.get_drf_response(
            request=request,
            data=new_lesson_block,
            serializer_class=LessonBlockDetailSerializer,
            status_code=HTTP_201_CREATED,
        )

    @throttle(rate="5/m")
    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="LessonBlock")
    @validate_serializer_data(serializer_class=LessonBlockUpdateSerializer)
    def partial_update(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Partialy update a lesson block by it's id"""

        found_lesson_block: LessonBlock = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_lesson_block)
        serializer: LessonBlockUpdateSerializer = kwargs["serializer"]
        serializer.save()
        cache.delete(LESSONS_CACHE_KEY)

        return DRFResponse(serializer.data, status=HTTP_200_OK)

    @throttle(rate="5/m")
    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="LessonBlock")
    def destroy(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """Delete a lesson block by it's id"""

        found_lesson_block: LessonBlock = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_lesson_block)
        found_lesson_block.delete()
        cache.delete(LESSONS_CACHE_KEY)

        return DRFResponse(status=HTTP_204_NO_CONTENT)
