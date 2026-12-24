from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, permissions

from .models import Category
from .serializers import CategorySerializer


class CategoryListView(generics.ListAPIView):
    """Read-only: categories are curated by admins in the Django admin."""

    permission_classes = [permissions.AllowAny]
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        now = timezone.now()
        running = Q(
            projects__is_hidden=False,
            projects__is_active=True,
            projects__start_time__lte=now,
            projects__end_time__gte=now,
        )
        return Category.objects.filter(is_active=True).annotate(projects_count=Count("projects", filter=running))
