from rest_framework import serializers

from .models import Category


class CategorySerializer(serializers.ModelSerializer):
    projects_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "projects_count"]
