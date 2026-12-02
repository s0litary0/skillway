from typing import Any, Type

from django.db.models import Prefetch

from rest_framework.viewsets import ViewSet
from rest_framework.request import Request as DRFRequest
from rest_framework.response import Response as DRFResponse
from rest_framework.decorators import action
from rest_framework.permissions import (
    AllowAny,
    IsAuthenticated,
    SAFE_METHODS,
    BasePermission,
)
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_400_BAD_REQUEST,
)

from apps.abstracts.mixins import DRFResponseMixin
from apps.abstracts.decorators import (
    validate_serializer_data,
    find_queryset_object_by_query_pk,
)
from apps.abstracts.paginators import DefaultPagination
from apps.lessons.serializers.lessons import (
    LessonListSerializer,
    LessonDetailSerializer,
    LessonCreateSerializer,
    LessonUpdateSerializer,
)
from apps.lessons.serializers.lesson_blocks import (
    LessonBlockListSerializer,
    LessonBlockCreateSerializer,
    LessonBlockDetailSerializer,
)
from apps.lessons.models import Lesson, LessonBlock


class LessonViewSet(DRFResponseMixin, ViewSet):
    """Lessons ViewSet for handling category-related actions"""

    queryset = Lesson.objects.prefetch_related(
        Prefetch(
            "blocks", 
            queryset=LessonBlock.objects.filter(deleted_at__isnull=True))
    ).filter(deleted_at__isnull=True)
    
    pagination_class = DefaultPagination

    def get_permissions(self) -> list[BasePermission]:
        permission_classes: list[Type[BasePermission]] = []

        if self.action in SAFE_METHODS:
            permission_classes = [AllowAny]
        elif self.action in ["create", "update", "partial_update", "destroy"]:
            permission_classes = [
                AllowAny,
            ]

        return [permission() for permission in permission_classes]

    def list(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """List all lessons"""

        lessons = self.queryset.all().order_by("-created_at")

        return self.get_drf_response(
            request=request,
            data=lessons,
            serializer_class=LessonListSerializer,
            many=True,
            paginator=self.pagination_class(),
            status_code=HTTP_200_OK,
        )

    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="Lesson")
    def retrieve(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """Retrive lesson for enrolled user by id"""

        found_lesson: Lesson = kwargs["object"]

        return self.get_drf_response(
            request=request,
            data=found_lesson,
            serializer_class=LessonDetailSerializer,
            status_code=HTTP_200_OK,
        )

    @validate_serializer_data(serializer_class=LessonCreateSerializer)
    def create(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """Create a new lesson instance"""

        serializer: LessonCreateSerializer = kwargs["serializer"]
        # validated_data: dict[str, Any] = kwargs["validated_data"]

        new_lesson: Lesson = serializer.save()

        return self.get_drf_response(
            request=request,
            data=new_lesson,
            serializer_class=LessonDetailSerializer,
            status_code=HTTP_201_CREATED,
        )

    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="Lesson")
    @validate_serializer_data(serializer_class=LessonUpdateSerializer)
    def partial_update(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Partialy update a lesson by it's id"""

        found_lesson: Lesson = kwargs["object"]
        # self.check_object_permissions(request=request, obj=found_lesson)
        serializer: LessonUpdateSerializer = kwargs["serializer"]
        serializer.save()

        return DRFResponse(serializer.data, status=HTTP_200_OK)

    @find_queryset_object_by_query_pk(queryset=queryset, entity_name="Lesson")
    def destroy(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
        """Delete a lesson by it's id"""

        found_lesson: Lesson = kwargs["object"]
        self.check_object_permissions(request=request, obj=found_lesson)
        found_lesson.delete()

        return DRFResponse(status=HTTP_204_NO_CONTENT)

    @action(
        methods=(
            "GET",
            "POST",
            # "PATCH"
        ),
        detail=True,
        url_path="blocks",
        url_name="blocks",
    )
    def blocks(
        self, request: DRFRequest, pk: int, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Handle lesson blocks-related requests"""

        blocks = LessonBlock.objects.filter(
            lesson_id=pk, deleted_at__isnull=True
        ).order_by("order")

        if request.method == "GET":
            return self.get_drf_response(
                request=request,
                data=blocks,
                serializer_class=LessonBlockListSerializer,
                many=True,
                status_code=HTTP_200_OK,
            )

        # if request.method == "POST":

        serializer = LessonBlockCreateSerializer(data=request.data)

        if serializer.is_valid():
            new_block = serializer.save()

            return self.get_drf_response(
                request=request,
                data=new_block,
                serializer_class=LessonBlockDetailSerializer,
                status_code=HTTP_201_CREATED,
            )

        return DRFResponse(data=serializer.errors, status=HTTP_400_BAD_REQUEST)
