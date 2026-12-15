from django.utils.translation import gettext_lazy as _

from rest_framework.serializers import ModelSerializer, ValidationError

from apps.courses.models import Category


class CategoryBaseSerializer(ModelSerializer):
    """Base serializer for category"""

    class Meta:

        model = Category
        fields = "__all__"


class CategoryListSerializer(CategoryBaseSerializer):
    """Serializer for listing categories"""

    class Meta(CategoryBaseSerializer.Meta):
        fields = ["id", "name"]


class CategoryDetailSerializer(CategoryBaseSerializer):
    """serializer for displaying category instance detail"""

    class Meta(CategoryBaseSerializer.Meta):
        fields = ["id", "name", "description", "created_at"]


class CategoryCreateSerializer(CategoryBaseSerializer):
    """Serializer for creating category instances"""

    class Meta(CategoryBaseSerializer.Meta):
        fields = ["name", "description"]

    def validate_name(self, value: str) -> str:
        """Category name must be unique"""

        value = value.strip()
        categories = Category.objects.filter(
            name__iexact=value, deleted_at__isnull=True
        )
        if self.instance:
            categories = categories.exclude(pk=self.instance.pk)

        if categories.exists():
            raise ValidationError(_("Category with this name already exists."))
        return value


class CategoryUpdateSerializer(CategoryCreateSerializer):
    """serializer for updating category instances"""

    class Meta(CategoryBaseSerializer.Meta):
        fields = ["name", "description"]
