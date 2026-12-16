from typing import Any, Optional, Type

from rest_framework.pagination import BasePagination
from rest_framework.request import Request as DRFRequest
from rest_framework.response import Response as DRFResponse
from rest_framework.serializers import Serializer
from rest_framework.status import HTTP_200_OK


class DRFResponseMixin:
    """Mixin to get DRF response"""

    def get_drf_response(
        self,
        request: DRFRequest,
        data: Any,
        serializer_class: Type[Serializer],
        serializer_context: dict[str, Any] | None = None,
        many: bool = False,
        paginator: Optional[BasePagination] = None,
        status_code: int = HTTP_200_OK,
    ) -> DRFResponse:
        """Serialize data"""


        context = serializer_context or {}
        print(serializer_context)
        print(context)

        if "request" not in context:
            context["request"] = request

        if paginator and many:
            objects: list = paginator.paginate_queryset(
                queryset=data, request=request, view=self
            )
            serializer: Serializer = serializer_class(
                objects, many=many, context=context
            )
            return paginator.get_paginated_response(serializer.data)

        serializer = serializer_class(
            data, many=many, context=context
        )
        return DRFResponse(data=serializer.data, status=status_code)