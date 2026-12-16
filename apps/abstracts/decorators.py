from functools import wraps
from typing import Any, Callable, Optional, Type, TypeVar

from django.db.models import Model, Manager, QuerySet
from django.utils.translation import gettext as _

from rest_framework.request import Request as DRFRequest
from rest_framework.response import Response as DRFResponse
from rest_framework.serializers import BaseSerializer, Serializer
from django_ratelimit.core import get_usage
from rest_framework.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_404_NOT_FOUND,
    HTTP_429_TOO_MANY_REQUESTS,
)


T = TypeVar("T", bound=Model)


def validate_serializer_data(
    serializer_class: Type[Serializer],
    many: bool = False,
) -> Callable:
    """Decorator to preprocess the request data validation"""

    def decorator(func: Callable[..., DRFResponse]) -> Callable:

        @wraps(func)
        def wrapper(
            self,
            request: DRFRequest,
            *args: Any,
            **kwargs: Any,
        ) -> DRFResponse:
            """Validate the request data using the provided serializer class."""

            local_context: dict[str, Any] = {"request": request}

            if request.method in ("POST", "PUT", "PATCH"):
                data = request.data
            else:
                data = request.query_params

            if "pk" in kwargs:
                local_context["pk"] = int(kwargs["pk"])

            if "object" in kwargs:
                local_context["object"] = kwargs["object"]

            serializer: BaseSerializer = serializer_class(
                instance=local_context.get("object"),
                data=data,
                context=local_context,
                many=many,
                partial=request.method == "PATCH",
            )
            if serializer.is_valid():
                kwargs["validated_data"] = serializer.validated_data.copy()
                kwargs["serializer"] = serializer
                return func(self, request, *args, **kwargs)

            return DRFResponse(
                data=serializer.errors,
                status=HTTP_400_BAD_REQUEST,
            )

        return wrapper

    return decorator


def find_queryset_object_by_query_pk(
    queryset: QuerySet[T] | Manager[T],
    entity_name: str,
) -> Callable:
    """Decorator to find an object by its pk in the queryset.
    
    - entity_name: the name of the entity which will be used in the error message.
    """

    def decorator(func: Callable[..., DRFResponse]) -> Callable:

        @wraps(func)
        def wrapper(
            self,
            request: DRFRequest,
            *args: Any,
            **kwargs: Any,
        ) -> DRFResponse:
            """Get the object from the queryset and pass it to the view. if the obj is not found return 404"""

            pk: Optional[str] = kwargs.get("pk", None)
            if not pk:
                return DRFResponse(
                    data={"details": [_("%(entity)s ID is required.") % {"entity": entity_name}]},
                    status=HTTP_400_BAD_REQUEST,
                )

            if not str(pk).isdigit():
                return DRFResponse(
                    data={"details": [_("%(entity)s ID must be a number.") % {"entity": entity_name}]},
                    status=HTTP_400_BAD_REQUEST,
                )

            try:
                kwargs["object"] = queryset.get(pk=pk)
                return func(self, request, *args, **kwargs)
            except queryset.model.DoesNotExist:
                return DRFResponse(
                    data={
                        "details": [
                            _("%(entity)s with ID %(pk)s hasn't been found.")
                            % {"entity": entity_name, "pk": pk}
                        ]
                    },
                    status=HTTP_404_NOT_FOUND,
                )
            except queryset.model.MultipleObjectsReturned:
                return DRFResponse(
                    data={
                        "details": [
                            _("Multiple %(entity)s objects returned for ID %(pk)s.")
                            % {"entity": entity_name, "pk": pk}
                        ]
                    },
                    status=HTTP_400_BAD_REQUEST,
                )

        return wrapper

    return decorator


def throttle(rate: str, key: str = "user_or_ip") -> Callable:
    """
    Decorator to limit the number of requests to an endpoint.

    - rate: "5/m" (also /s, /h, /d)
    - key: "user", "ip" or "user_or_ip"
    """

    def decorator(func: Callable) -> Callable:

        @wraps(func)
        def wrapper(self, request: DRFRequest, *args: Any, **kwargs: Any) -> DRFResponse:
            """Count the request, answer 429 if the limit is over."""

            usage: Optional[dict[str, Any]] = get_usage(
                request,
                # every endpoint has its own counter: ReviewViewSet.create
                group=func.__qualname__,
                key=key,
                rate=rate,
                increment=True,
            )
            if usage is not None and usage["should_limit"]:
                retry_after: int = usage["time_left"]
                response = DRFResponse(
                    data={
                        "detail": _("Too many requests. Please try again later."),
                        "retry_after": retry_after,
                    },
                    status=HTTP_429_TOO_MANY_REQUESTS,
                )
                response["Retry-After"] = retry_after
                return response
            return func(self, request, *args, **kwargs)

        return wrapper

    return decorator