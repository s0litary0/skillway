from django.core.cache import cache
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from apps.abstracts.decorators import (
    find_queryset_object_by_query_pk, throttle, validate_serializer_data,
)
from apps.abstracts.mixins import DRFResponseMixin
from apps.abstracts.paginators import DefaultPagination
from apps.attempts.models import TestQuestionAttempt, TestQuestionAttemptAnswer
from apps.attempts.permissions import IsAttemptInProgress, IsAttemptOwner
from apps.attempts.serializers.answers import (
    AnswerListFiltersSerializer,
    TestQuestionAttemptAnswerCreateSerializer as AnswerCreate,
    TestQuestionAttemptAnswerDetailSerializer as AnswerDetail,
    TestQuestionAttemptAnswerListSerializer as AnswerList,
    TestQuestionAttemptAnswerUpdateSerializer as AnswerUpdate,
)
from apps.attempts.serializers.attempts import (
    AttemptListFiltersSerializer,
    TestQuestionAttemptCreateSerializer as AttemptCreate,
    TestQuestionAttemptDetailSerializer as AttemptDetail,
    TestQuestionAttemptListSerializer as AttemptList,
    TestQuestionAttemptUpdateSerializer as AttemptUpdate,
)
from apps.attempts.services.answer_service import get_attempt_answers
from apps.attempts.services.attempt_service import (
    delete_attempt, finish_attempt, get_user_attempts,
)
from apps.attempts.services.result_service import get_attempt_result

RESULT_CACHE_KEY = "attempts:result:{}"
RESULT_CACHE_TIMEOUT = 60 * 5

attempts_qs = TestQuestionAttempt.objects.filter(
    deleted_at__isnull=True, test_question_block__deleted_at__isnull=True
)
answers_qs = TestQuestionAttemptAnswer.objects.filter(
    deleted_at__isnull=True, test_question_attempt__deleted_at__isnull=True
).select_related("test_question_attempt")


class AttemptViewSet(DRFResponseMixin, ViewSet):

    def get_permissions(self):
        classes = [IsAuthenticated, IsAttemptOwner]
        if self.action in ("partial_update", "finish"):
            classes.append(IsAttemptInProgress)
        return [permission() for permission in classes]

    @validate_serializer_data(serializer_class=AttemptListFiltersSerializer)
    def list(self, request, *args, **kwargs):
        filters = kwargs["validated_data"]

        attempts = get_user_attempts(request.user)

        if "status" in filters:
            attempts = attempts.filter(
                status=filters["status"]
            )

        if "test_question_block" in filters:
            attempts = attempts.filter(
                test_question_block_id=filters[
                    "test_question_block"
                ]
            )

        return self.get_drf_response(
            request,
            attempts,
            AttemptList,
            many=True,
            paginator=DefaultPagination(),
        )

    @find_queryset_object_by_query_pk(attempts_qs, _("Attempt"))
    def retrieve(self, request, *args, **kwargs):
        self.check_object_permissions(request, kwargs["object"])
        return self.get_drf_response(request, kwargs["object"], AttemptDetail)

    @throttle(rate="10/m")
    @validate_serializer_data(serializer_class=AttemptCreate)
    def create(self, request, *args, **kwargs):
        attempt = kwargs["serializer"].save()
        return self.get_drf_response(request, attempt, AttemptDetail, status_code=201)

    @find_queryset_object_by_query_pk(attempts_qs, _("Attempt"))
    @validate_serializer_data(serializer_class=AttemptUpdate)
    def partial_update(self, request, *args, **kwargs):
        return self._finish(request, kwargs["object"])

    @find_queryset_object_by_query_pk(attempts_qs, _("Attempt"))
    def destroy(self, request, *args, **kwargs):
        attempt = kwargs["object"]
        self.check_object_permissions(request, attempt)
        delete_attempt(attempt)
        cache.delete(RESULT_CACHE_KEY.format(attempt.pk))
        return Response(status=204)

    @action(detail=True, methods=("post",))
    @find_queryset_object_by_query_pk(attempts_qs, _("Attempt"))
    def finish(self, request, *args, **kwargs):
        return self._finish(request, kwargs["object"])

    def _finish(self, request, attempt):
        self.check_object_permissions(request, attempt)
        try:
            finish_attempt(attempt, get_language() or "en")
        except ValueError as error:
            raise ValidationError({"details": [str(error)]})
        attempt.refresh_from_db()
        return self.get_drf_response(request, attempt, AttemptDetail)

    @action(detail=True, methods=("get",))
    @find_queryset_object_by_query_pk(attempts_qs, _("Attempt"))
    def result(self, request, *args, **kwargs):
        attempt = kwargs["object"]
        self.check_object_permissions(request, attempt)
        if attempt.status != TestQuestionAttempt.Status.COMPLETED:
            raise ValidationError({"details": [_("Finish the attempt first.")]})
        key = RESULT_CACHE_KEY.format(attempt.pk)
        data = cache.get(key)
        if data is None:
            data = get_attempt_result(attempt.pk, request.user)
            cache.set(key, data, RESULT_CACHE_TIMEOUT)
        return Response(data)

    @action(detail=True, methods=("get",))
    @find_queryset_object_by_query_pk(attempts_qs, _("Attempt"))
    def answers(self, request, *args, **kwargs):
        attempt = kwargs["object"]
        self.check_object_permissions(request, attempt)
        return self.get_drf_response(
            request, get_attempt_answers(attempt.pk, request.user), AnswerList,
            many=True, paginator=DefaultPagination(),
        )


class AttemptAnswerViewSet(DRFResponseMixin, ViewSet):

    def get_permissions(self):
        classes = [IsAuthenticated, IsAttemptOwner]
        if self.action in ("partial_update", "destroy"):
            classes.append(IsAttemptInProgress)
        return [permission() for permission in classes]


    @validate_serializer_data(
        serializer_class=AnswerListFiltersSerializer
    )
    def list(self, request, *args, **kwargs):
        filters = kwargs["validated_data"]

        answers = answers_qs.filter(
            test_question_attempt__user=request.user
        )

        if "test_question_attempt" in filters:
            answers = answers.filter(
                test_question_attempt_id=filters["test_question_attempt"]
            )

        if "test_question" in filters:
            answers = answers.filter(
                test_question_id=filters["test_question"]
            )

        return self.get_drf_response(
            request,
            answers.order_by("created_at"),
            AnswerList,
            many=True,
            paginator=DefaultPagination(),
        )    

    @find_queryset_object_by_query_pk(answers_qs, _("Answer"))
    def retrieve(self, request, *args, **kwargs):
        self.check_object_permissions(request, kwargs["object"])
        return self.get_drf_response(request, kwargs["object"], AnswerDetail)

    @throttle(rate="30/m", key="user")
    @validate_serializer_data(serializer_class=AnswerCreate)
    def create(self, request, *args, **kwargs):
        answer = kwargs["serializer"].save()
        return self.get_drf_response(request, answer, AnswerDetail, status_code=201)

    @find_queryset_object_by_query_pk(answers_qs, _("Answer"))
    @validate_serializer_data(serializer_class=AnswerUpdate)
    def partial_update(self, request, *args, **kwargs):
        self.check_object_permissions(request, kwargs["object"])
        answer = kwargs["serializer"].save()
        return self.get_drf_response(request, answer, AnswerDetail)

    @find_queryset_object_by_query_pk(answers_qs, _("Answer"))
    def destroy(self, request, *args, **kwargs):
        self.check_object_permissions(request, kwargs["object"])
        kwargs["object"].delete()
        return Response(status=204)
