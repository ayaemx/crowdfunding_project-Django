from django.db.models import Count, Q
from rest_framework import generics, permissions

from .models import Tag
from .serializers import TagSerializer


class PopularTagsView(generics.ListAPIView):
    """Read-only: tags are created when campaigns use them."""

    permission_classes = [permissions.AllowAny]
    serializer_class = TagSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Tag.objects.annotate(projects_count=Count("projects", filter=Q(projects__is_hidden=False)))
        if q := self.request.query_params.get("q", "").strip().lower()[:30]:
            qs = qs.filter(name__icontains=q)
        return qs.filter(projects_count__gt=0).order_by("-projects_count", "name")[:20]
