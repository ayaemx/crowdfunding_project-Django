from rest_framework import serializers

from .models import Tag


class TagSerializer(serializers.ModelSerializer):
    projects_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Tag
        fields = ["id", "name", "slug", "projects_count"]
