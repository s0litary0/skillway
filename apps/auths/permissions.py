from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.auths.models import User


class IsUserOwner(BasePermission):
    def has_object_permission(
                              self,
                              request: Request,
                              view: APIView,
                              obj: User,
    )-> bool:
        return request.user.pk == obj.pk
