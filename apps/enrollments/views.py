from functools import wraps
from typing import Any, Callable, TypeVar, cast

from django.db.models import Model, QuerySet
from django.utils import timezone
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _

from rest_framework.decorators import action
from rest_framework.request import Request as DRFRequest
from rest_framework.response import Response as DRFResponse
from rest_framework.status import (
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_400_BAD_REQUEST,
)
from rest_framework.viewsets import ViewSet

from apps.abstracts.decorators import (
    find_queryset_object_by_query_pk,
    throttle,
    validate_serializer_data,
)
from apps.abstracts.mixins import DRFResponseMixin
from apps.abstracts.paginators import DefaultPagination
from apps.enrollments import services
from apps.enrollments.models import (
    Enrollment,
    LessonBlockProgress,
    LessonProgress,
)
from apps.enrollments.permissions import (
    IsEnrollmentActiveOrReadOnly,
    IsEnrollmentOwnerOrStaff,
)
from apps.enrollments.serializers.enrollments import (
    EnrollmentCreateSerializer,
    EnrollmentDetailSerializer,
    EnrollmentListFiltersSerializer,
    EnrollmentListSerializer,
    EnrollmentUpdateSerializer,
)
from apps.enrollments.serializers.lesson_block_progress import (
    BlockCompletionFilterSerializer,
    LessonBlockProgressCreateSerializer,
    LessonBlockProgressDetailSerializer,
    LessonBlockProgressListFiltersSerializer,
    LessonBlockProgressListSerializer,
    LessonBlockProgressUpdateSerializer,
)
from apps.enrollments.serializers.lesson_progress import (
    LessonProgressCreateSerializer,
    LessonProgressDetailSerializer,
    LessonProgressListFiltersSerializer,
    LessonProgressListSerializer,
    LessonProgressUpdateSerializer,
)
from apps.enrollments.tasks import (
    send_course_completion_email,
    send_enrollment_welcome_email,
)


# any viewset method: takes the request and returns a response
ViewMethod = Callable[..., DRFResponse]
ModelT = TypeVar("ModelT", bound=Model)

# names for the "not found" messages, they are still translated lazily.
# the decorator expects str, cast() only tells this to mypy
ENROLLMENT_NAME: str = cast(str, _("Enrollment"))
LESSON_PROGRESS_NAME: str = cast(str, _("Lesson progress"))
BLOCK_PROGRESS_NAME: str = cast(str, _("Block progress"))


# name of the url parameter -> field we filter by
ENROLLMENT_LOOKUPS: dict[str, str] = {
    "status": "status",
    "course": "course_id",
}
LESSON_PROGRESS_LOOKUPS: dict[str, str] = {
    "enrollment": "enrollment_id",
    "lesson": "lesson_id",
    "is_completed": "is_completed",
}
BLOCK_PROGRESS_LOOKUPS: dict[str, str] = {
    "lesson_progress": "lesson_progress_id",
    "lesson_block": "lesson_block_id",
    "type": "lesson_block__type",
    "is_completed": "is_completed",
}


def apply_filters(
    queryset: QuerySet[ModelT],
    filters: dict[str, Any],
    lookups: dict[str, str],
) -> QuerySet[ModelT]:
    """Filter only by the parameters that were really sent."""

    return queryset.filter(
        **{
            lookups[name]: value
            for name, value in filters.items()
            if value is not None
        }
    )


def get_user_id(request: DRFRequest) -> int:
    """All views here require login, so the id is always there."""

    return cast(int, request.user.pk)


def error_response(message: str | Promise) -> DRFResponse:
    """Small helper so I don't repeat the 400 response."""

    return DRFResponse(
        data={"details": [message]}, status=HTTP_400_BAD_REQUEST
    )


def check_object_access(func: ViewMethod) -> ViewMethod:
    """Check permissions first, only then validate the data."""

    @wraps(func)
    def wrapper(
        self: ViewSet, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        self.check_object_permissions(request=request, obj=kwargs["object"])
        return func(self, request, *args, **kwargs)

    return wrapper


class EnrollmentViewSet(DRFResponseMixin, ViewSet):
    """CRUD for enrollments plus drop, resume, complete and stats."""

    queryset = Enrollment.objects.filter(
        deleted_at__isnull=True
    ).select_related("course", "student")
    permission_classes = (IsEnrollmentOwnerOrStaff,)
    pagination_class = DefaultPagination

    def get_user_queryset(self) -> QuerySet[Enrollment]:
        """Staff sees all, students see only theirs."""

        if self.request.user.is_staff:
            return self.queryset.all()
        return self.queryset.filter(student_id=get_user_id(self.request))

    @validate_serializer_data(serializer_class=EnrollmentListFiltersSerializer)
    def list(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Courses of the user, with filters."""

        enrollments = apply_filters(
            self.get_user_queryset(),
            kwargs["validated_data"],
            ENROLLMENT_LOOKUPS,
        )

        return self.get_drf_response(
            request=request,
            data=enrollments.order_by("-created_at", "-id"),
            serializer_class=EnrollmentListSerializer,
            many=True,
            paginator=self.pagination_class(),
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=ENROLLMENT_NAME
    )
    def retrieve(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """One enrollment with lessons."""

        self.check_object_permissions(request=request, obj=kwargs["object"])

        return self.get_drf_response(
            request=request,
            data=kwargs["object"],
            serializer_class=EnrollmentDetailSerializer,
        )

    # max 5 per minute, so nobody can spam
    @throttle(rate="5/m", key="user")
    @validate_serializer_data(serializer_class=EnrollmentCreateSerializer)
    def create(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Join a course."""

        enrollment: Enrollment = kwargs["serializer"].save()
        # cache is old now
        services.clear_enrollment_cache(enrollment)
        # email is sent in background, user doesn't wait
        send_enrollment_welcome_email.delay(enrollment.pk)

        return self.get_drf_response(
            request=request,
            data=enrollment,
            serializer_class=EnrollmentDetailSerializer,
            status_code=HTTP_201_CREATED,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=ENROLLMENT_NAME
    )
    @check_object_access
    @validate_serializer_data(serializer_class=EnrollmentUpdateSerializer)
    def partial_update(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Change the status."""

        enrollment: Enrollment = kwargs["serializer"].save()
        services.clear_enrollment_cache(enrollment)

        return self.get_drf_response(
            request=request,
            data=enrollment,
            serializer_class=EnrollmentDetailSerializer,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=ENROLLMENT_NAME
    )
    def destroy(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Soft delete, the row stays in db."""

        self.check_object_permissions(request=request, obj=kwargs["object"])
        kwargs["object"].delete()
        services.clear_enrollment_cache(kwargs["object"])

        return DRFResponse(status=HTTP_204_NO_CONTENT)

    @action(methods=("POST",), detail=True, url_path="drop", url_name="drop")
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=ENROLLMENT_NAME
    )
    def drop(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Leave the course."""

        enrollment: Enrollment = kwargs["object"]
        self.check_object_permissions(request=request, obj=enrollment)

        if enrollment.status != Enrollment.Status.ACTIVE:
            return error_response(
                _("Only an active enrollment can be dropped.")
            )

        enrollment.status = Enrollment.Status.DROPPED
        enrollment.save(update_fields=["status", "updated_at"])
        services.clear_enrollment_cache(enrollment)

        return self.get_drf_response(
            request=request,
            data=enrollment,
            serializer_class=EnrollmentDetailSerializer,
        )

    @action(
        methods=("POST",),
        detail=True,
        url_path="resume",
        url_name="resume",
    )
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=ENROLLMENT_NAME
    )
    def resume(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Come back to a dropped course."""

        enrollment: Enrollment = kwargs["object"]
        self.check_object_permissions(request=request, obj=enrollment)

        if enrollment.status != Enrollment.Status.DROPPED:
            return error_response(
                _("Only a dropped enrollment can be resumed.")
            )

        enrollment.status = Enrollment.Status.ACTIVE
        enrollment.save(update_fields=["status", "updated_at"])
        services.clear_enrollment_cache(enrollment)

        return self.get_drf_response(
            request=request,
            data=enrollment,
            serializer_class=EnrollmentDetailSerializer,
        )

    @action(
        methods=("POST",),
        detail=True,
        url_path="complete",
        url_name="complete",
    )
    @throttle(rate="3/m", key="user_or_ip")
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=ENROLLMENT_NAME
    )
    def complete(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Finish the course."""

        enrollment: Enrollment = kwargs["object"]
        self.check_object_permissions(request=request, obj=enrollment)

        if enrollment.status != Enrollment.Status.ACTIVE:
            return error_response(
                _("Only an active enrollment can be completed.")
            )

        # can't finish the course until all lessons are done
        statistics = services.get_lessons_statistics(enrollment)
        if (
            not statistics["total_lessons"]
            or statistics["completed_lessons"] < statistics["total_lessons"]
        ):
            return error_response(
                _("Complete all lessons of the course first.")
            )

        enrollment.status = Enrollment.Status.COMPLETED
        enrollment.progress = 100
        enrollment.completed_at = timezone.now()
        enrollment.save(
            update_fields=["status", "progress", "completed_at", "updated_at"]
        )
        services.clear_enrollment_cache(enrollment)
        send_course_completion_email.delay(enrollment.pk)

        return self.get_drf_response(
            request=request,
            data=enrollment,
            serializer_class=EnrollmentDetailSerializer,
        )

    @action(
        methods=("GET",),
        detail=True,
        url_path="progress",
        url_name="progress",
    )
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=ENROLLMENT_NAME
    )
    def progress(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Percent and lesson counts."""

        enrollment: Enrollment = kwargs["object"]
        self.check_object_permissions(request=request, obj=enrollment)

        return DRFResponse(data=services.get_progress_report(enrollment))

    @action(methods=("GET",), detail=False, url_path="stats", url_name="stats")
    def stats(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """My courses counted by status."""

        return DRFResponse(data=services.get_user_stats(get_user_id(request)))


class LessonProgressViewSet(DRFResponseMixin, ViewSet):
    """CRUD for lesson progress."""

    queryset = LessonProgress.objects.filter(
        deleted_at__isnull=True, enrollment__deleted_at__isnull=True
    ).select_related("enrollment", "lesson")
    permission_classes = (
        IsEnrollmentOwnerOrStaff,
        IsEnrollmentActiveOrReadOnly,
    )
    pagination_class = DefaultPagination

    @validate_serializer_data(
        serializer_class=LessonProgressListFiltersSerializer
    )
    def list(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """My lessons, with filters."""

        items = self.queryset.all()
        if not request.user.is_staff:
            items = items.filter(enrollment__student_id=get_user_id(request))
        # filters go after the owner check, so nobody sees foreign rows
        items = apply_filters(
            items, kwargs["validated_data"], LESSON_PROGRESS_LOOKUPS
        )

        return self.get_drf_response(
            request=request,
            data=items.order_by("-created_at", "-id"),
            serializer_class=LessonProgressListSerializer,
            many=True,
            paginator=self.pagination_class(),
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=LESSON_PROGRESS_NAME
    )
    def retrieve(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """One lesson with blocks."""

        self.check_object_permissions(request=request, obj=kwargs["object"])

        return self.get_drf_response(
            request=request,
            data=kwargs["object"],
            serializer_class=LessonProgressDetailSerializer,
        )

    @validate_serializer_data(serializer_class=LessonProgressCreateSerializer)
    def create(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Start a lesson."""

        lesson_progress: LessonProgress = kwargs["serializer"].save()
        services.recalculate_enrollment_progress(lesson_progress.enrollment)

        return self.get_drf_response(
            request=request,
            data=lesson_progress,
            serializer_class=LessonProgressDetailSerializer,
            status_code=HTTP_201_CREATED,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=LESSON_PROGRESS_NAME
    )
    @check_object_access
    @validate_serializer_data(serializer_class=LessonProgressUpdateSerializer)
    def partial_update(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Check or uncheck it."""

        lesson_progress: LessonProgress = kwargs["serializer"].save()
        services.recalculate_enrollment_progress(lesson_progress.enrollment)

        return self.get_drf_response(
            request=request,
            data=lesson_progress,
            serializer_class=LessonProgressDetailSerializer,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=LESSON_PROGRESS_NAME
    )
    def destroy(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Soft delete, then recount."""

        self.check_object_permissions(request=request, obj=kwargs["object"])
        kwargs["object"].delete()
        services.recalculate_enrollment_progress(kwargs["object"].enrollment)

        return DRFResponse(status=HTTP_204_NO_CONTENT)

    @action(
        methods=("POST",),
        detail=True,
        url_path="complete",
        url_name="complete",
    )
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=LESSON_PROGRESS_NAME
    )
    def complete(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Mark the lesson as done."""

        found: LessonProgress = kwargs["object"]
        self.check_object_permissions(request=request, obj=found)

        if found.is_completed:
            return error_response(_("The lesson is already completed."))

        found.is_completed = True
        found.completed_at = timezone.now()
        found.save(
            update_fields=["is_completed", "completed_at", "updated_at"]
        )
        services.recalculate_enrollment_progress(found.enrollment)

        return self.get_drf_response(
            request=request,
            data=found,
            serializer_class=LessonProgressDetailSerializer,
        )

    @action(
        methods=("GET",), detail=True, url_path="blocks", url_name="blocks"
    )
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=LESSON_PROGRESS_NAME
    )
    @check_object_access
    @validate_serializer_data(
        serializer_class=BlockCompletionFilterSerializer
    )
    def blocks(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """All blocks of this lesson."""

        found: LessonProgress = kwargs["object"]
        items = apply_filters(
            found.block_progress.filter(deleted_at__isnull=True),
            kwargs["validated_data"],
            BLOCK_PROGRESS_LOOKUPS,
        )

        return self.get_drf_response(
            request=request,
            data=items.order_by("lesson_block__order"),
            serializer_class=LessonBlockProgressListSerializer,
            many=True,
        )


class LessonBlockProgressViewSet(DRFResponseMixin, ViewSet):
    """CRUD for block progress."""

    queryset = LessonBlockProgress.objects.filter(
        deleted_at__isnull=True,
        lesson_progress__deleted_at__isnull=True,
        lesson_progress__enrollment__deleted_at__isnull=True,
    ).select_related("lesson_progress__enrollment", "lesson_block")
    permission_classes = (
        IsEnrollmentOwnerOrStaff,
        IsEnrollmentActiveOrReadOnly,
    )
    pagination_class = DefaultPagination

    @validate_serializer_data(
        serializer_class=LessonBlockProgressListFiltersSerializer
    )
    def list(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """My blocks, with filters."""

        items = self.queryset.all()
        if not request.user.is_staff:
            items = items.filter(
                lesson_progress__enrollment__student_id=get_user_id(request)
            )
        items = apply_filters(
            items, kwargs["validated_data"], BLOCK_PROGRESS_LOOKUPS
        )

        return self.get_drf_response(
            request=request,
            data=items.order_by("-created_at", "-id"),
            serializer_class=LessonBlockProgressListSerializer,
            many=True,
            paginator=self.pagination_class(),
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=BLOCK_PROGRESS_NAME
    )
    def retrieve(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """One block."""

        self.check_object_permissions(request=request, obj=kwargs["object"])

        return self.get_drf_response(
            request=request,
            data=kwargs["object"],
            serializer_class=LessonBlockProgressDetailSerializer,
        )

    @validate_serializer_data(
        serializer_class=LessonBlockProgressCreateSerializer
    )
    def create(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Start a block."""

        # block isn't created yet, so check the lesson progress
        self.check_object_permissions(
            request=request, obj=kwargs["validated_data"]["lesson_progress"]
        )
        block_progress: LessonBlockProgress = kwargs["serializer"].save()
        services.sync_lesson_completion(block_progress.lesson_progress)

        return self.get_drf_response(
            request=request,
            data=block_progress,
            serializer_class=LessonBlockProgressDetailSerializer,
            status_code=HTTP_201_CREATED,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=BLOCK_PROGRESS_NAME
    )
    @check_object_access
    @validate_serializer_data(
        serializer_class=LessonBlockProgressUpdateSerializer
    )
    def partial_update(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Check or uncheck it."""

        block_progress: LessonBlockProgress = kwargs["serializer"].save()
        services.sync_lesson_completion(block_progress.lesson_progress)

        return self.get_drf_response(
            request=request,
            data=block_progress,
            serializer_class=LessonBlockProgressDetailSerializer,
        )

    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=BLOCK_PROGRESS_NAME
    )
    def destroy(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Soft delete, then recount."""

        found: LessonBlockProgress = kwargs["object"]
        self.check_object_permissions(request=request, obj=found)

        found.delete()
        services.sync_lesson_completion(found.lesson_progress)

        return DRFResponse(status=HTTP_204_NO_CONTENT)

    @action(
        methods=("POST",),
        detail=True,
        url_path="complete",
        url_name="complete",
    )
    @throttle(rate="30/m", key="user")
    @find_queryset_object_by_query_pk(
        queryset=queryset, entity_name=BLOCK_PROGRESS_NAME
    )
    def complete(
        self, request: DRFRequest, *args: Any, **kwargs: Any
    ) -> DRFResponse:
        """Mark the block as done."""

        found: LessonBlockProgress = kwargs["object"]
        self.check_object_permissions(request=request, obj=found)

        found.is_completed = True
        found.save(update_fields=["is_completed"])
        services.sync_lesson_completion(found.lesson_progress)

        return self.get_drf_response(
            request=request,
            data=found,
            serializer_class=LessonBlockProgressDetailSerializer,
        )
