from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, F, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from .models import Donation, Project, ProjectReport, Rating
from .serializers import (
    BackerSerializer,
    CancelSerializer,
    DonateSerializer,
    MyDonationSerializer,
    ProjectCardSerializer,
    ProjectDetailSerializer,
    ProjectUpdateSerializer,
    ProjectWriteSerializer,
    RateSerializer,
    ReportSerializer,
)

SORTS = {
    "newest": ("-created_at",),
    "ending": ("end_time",),
    "most_funded": ("-raised",),
    "popular": ("-backers", "-raised"),
    "top_rated": (F("rating_avg").desc(nulls_last=True), "-rating_count"),
}


class IsOwnerOrReadOnly(permissions.BasePermission):
    message = "Only the campaign's creator can do that."

    def has_object_permission(self, request, view, obj):
        return request.method in permissions.SAFE_METHODS or obj.owner_id == request.user.id


def base_queryset():
    return (
        Project.objects.select_related("category", "owner")
        .prefetch_related("pictures", "tags")
        .with_stats()
    )


class ProjectViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Campaigns. There is deliberately no DELETE: owners cancel, moderators hide,
    so donation records are never silently destroyed."""

    parser_classes = (JSONParser, MultiPartParser, FormParser)
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]

    def get_throttles(self):
        self.throttle_scope = {
            "create": "write", "update": "write", "partial_update": "write", "donate": "donate",
            "report": "report", "post_update": "write", "rate": "write", "request_featured": "write",
        }.get(self.action)  # fmt: skip
        return super().get_throttles()

    def get_queryset(self):
        qs = base_queryset()
        user = self.request.user
        if self.action == "list":
            return self._filtered(qs.public())
        # Owners and moderators may still open a hidden campaign; everyone else gets 404.
        if user.is_authenticated and user.is_staff:
            return qs
        if user.is_authenticated:
            return qs.filter(Q(is_hidden=False) | Q(owner=user))
        return qs.public()

    def _filtered(self, qs):
        p = self.request.query_params
        if q := p.get("search", "").strip()[:100]:
            # Tags through a subquery: joining them would repeat rows and need DISTINCT
            # over every column, which was the slowest part of searching.
            tagged = Project.tags.through.objects.filter(tag__name__icontains=q).values("project_id")
            qs = qs.filter(Q(title__icontains=q) | Q(details__icontains=q) | Q(pk__in=tagged))
        if category := p.get("category"):
            qs = qs.filter(category__slug=category)
        if tag := p.get("tag"):
            qs = qs.filter(pk__in=Project.tags.through.objects.filter(tag__name__iexact=tag).values("project_id"))
        now = timezone.now()
        state = p.get("status", "running")
        if state == "running":
            qs = qs.filter(is_active=True, start_time__lte=now, end_time__gte=now)
        elif state == "ending":
            qs = qs.filter(is_active=True, start_time__lte=now, end_time__gte=now, end_time__lte=now + timedelta(days=7))
        elif state == "funded":
            qs = qs.filter(raised__gte=F("total_target"))
        elif state == "ended":
            qs = qs.filter(Q(end_time__lt=now) | Q(is_active=False))
        # "all" applies no status filter
        return qs.order_by(*SORTS.get(p.get("sort"), SORTS["newest"]), "-id")

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return ProjectWriteSerializer
        if self.action == "list":
            return ProjectCardSerializer
        return ProjectDetailSerializer

    def create(self, request, *args, **kwargs):
        serializer = ProjectWriteSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        project = serializer.save()
        return Response(self._detail(project.pk), status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        project = self.get_object()
        if project.status not in ("upcoming", "running"):
            raise PermissionDenied("Ended, cancelled or hidden campaigns can't be edited.")
        serializer = ProjectWriteSerializer(project, data=request.data, partial=True, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(self._detail(project.pk))

    def _detail(self, pk):
        return ProjectDetailSerializer(base_queryset().get(pk=pk), context=self.get_serializer_context()).data

    # --- Owner actions ------------------------------------------------------

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        project = self.get_object()
        if project.owner_id != request.user.id:
            raise PermissionDenied("Only the campaign's creator can cancel it.")
        if not project.can_be_cancelled:
            raise ValidationError({"detail": "Campaigns can only be cancelled while under 25% funded."})
        data = CancelSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        project.is_active = False
        project.cancelled_at = timezone.now()
        project.cancel_reason = data.validated_data["reason"]
        # A cancelled campaign has no place in the featured row or the moderators' queue.
        project.is_featured, project.featured_status = False, Project.FEATURED_NONE
        project.save(update_fields=[
            "is_active", "cancelled_at", "cancel_reason", "is_featured", "featured_status", "updated_at",
        ])  # fmt: skip
        return Response(self._detail(project.pk))

    @action(detail=True, methods=["post"], url_path="request-featured")
    def request_featured(self, request, pk=None):
        project = self.get_object()
        if project.owner_id != request.user.id:
            raise PermissionDenied("Only the campaign's creator can request this.")
        if project.status not in ("upcoming", "running"):
            raise ValidationError({"detail": "Only upcoming or running campaigns can be featured."})
        if project.featured_status in (Project.FEATURED_REQUESTED, Project.FEATURED_APPROVED):
            raise ValidationError({"detail": "This campaign already has a featured request."})
        project.featured_status = Project.FEATURED_REQUESTED
        project.save(update_fields=["featured_status", "updated_at"])
        return Response({"featured_status": project.featured_status})

    @action(detail=True, methods=["get", "post"])
    def updates(self, request, pk=None):
        project = self.get_object()
        if request.method == "GET":
            return Response(ProjectUpdateSerializer(project.updates.all()[:50], many=True).data)
        if project.owner_id != request.user.id:
            raise PermissionDenied("Only the campaign's creator can post updates.")
        if project.is_hidden:
            raise PermissionDenied("Hidden campaigns can't post updates.")
        serializer = ProjectUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(project=project)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    # --- Visitor actions ----------------------------------------------------

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def donate(self, request, pk=None):
        serializer = DonateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        key = request.headers.get("Idempotency-Key", "").strip() or None
        if key and len(key) > 64:
            raise ValidationError({"detail": "Idempotency-Key is too long."})
        with transaction.atomic():
            # Lock the campaign row so status checks and the insert happen together.
            project = get_object_or_404(Project.objects.select_for_update(), pk=pk, is_hidden=False)
            if key and (earlier := Donation.objects.filter(donor=request.user, idempotency_key=key).first()):
                return self._replay(earlier, project, serializer.validated_data)
            if project.owner_id == request.user.id:
                raise ValidationError({"detail": "You can't donate to your own campaign."})
            if project.status != "running":
                raise ValidationError({"detail": {
                    "upcoming": "This campaign hasn't started yet.",
                    "ended": "This campaign has ended.",
                    "cancelled": "This campaign was cancelled.",
                }.get(project.status, "This campaign isn't accepting donations.")})  # fmt: skip
            donation = Donation.objects.create(
                donor=request.user, project=project, idempotency_key=key, **serializer.validated_data
            )
        return self._donated(donation, status.HTTP_201_CREATED)

    def _donated(self, donation, code):
        return Response(
            {
                "donation": BackerSerializer(donation, context={"request": self.request}).data,
                "project": self._detail(donation.project_id),
            },
            status=code,
        )

    def _replay(self, earlier, project, data):
        """The same click again: answer with the first donation, and record nothing new."""
        if earlier.project_id == project.pk and earlier.amount == data["amount"]:
            return self._donated(earlier, status.HTTP_200_OK)
        return Response(
            {"error": {"code": "conflict", "message": "This donation was already sent with different details."}},
            status=status.HTTP_409_CONFLICT,
        )

    @action(detail=True, methods=["get"], permission_classes=[permissions.AllowAny])
    def backers(self, request, pk=None):
        project = self.get_object()
        donations = project.donations.select_related("donor")[:30]
        return Response(BackerSerializer(donations, many=True, context={"request": request}).data)

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def rate(self, request, pk=None):
        project = self.get_object()
        if project.owner_id == request.user.id:
            raise ValidationError({"detail": "You can't rate your own campaign."})
        if not project.donations.filter(donor=request.user).exists():
            raise ValidationError({"detail": "Only backers can rate a campaign."})
        serializer = RateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        Rating.objects.update_or_create(user=request.user, project=project, defaults=serializer.validated_data)
        return Response(self._detail(project.pk))

    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def report(self, request, pk=None):
        project = self.get_object()
        if project.owner_id == request.user.id:
            raise ValidationError({"detail": "You can't report your own campaign."})
        if project.reports.filter(reporter=request.user).exists():
            raise ValidationError({"detail": "You've already reported this campaign. Our team will review it."})
        serializer = ReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(project=project, reporter=request.user)
        return Response({"detail": "Thanks. Our moderators will review this campaign."}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], permission_classes=[permissions.AllowAny])
    def similar(self, request, pk=None):
        project = self.get_object()
        tag_ids = list(project.tags.values_list("id", flat=True))
        # Choose the six with a light query first, then load totals and photos for those six
        # only. Doing both in one query computed every total for every candidate.
        shared = Project.tags.through.objects.filter(project=OuterRef("pk"), tag__in=tag_ids).values("project")
        donors = Donation.objects.filter(project=OuterRef("pk")).values("project")
        picks = list(
            Project.objects.running()
            .exclude(pk=project.pk)
            .annotate(
                shared=Coalesce(Subquery(shared.annotate(n=Count("id")).values("n")), 0),
                fans=Coalesce(Subquery(donors.annotate(n=Count("donor", distinct=True)).values("n")), 0),
            )
            .filter(Q(category=project.category) | Q(shared__gt=0))
            .order_by("-shared", "-fans", "-id")
            .values_list("pk", flat=True)[:6]
        )
        qs = sorted(base_queryset().filter(pk__in=picks), key=lambda p: picks.index(p.pk))
        return Response(ProjectCardSerializer(qs, many=True, context={"request": request}).data)

    # --- The signed-in user's own data ---------------------------------------

    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def mine(self, request):
        qs = base_queryset().filter(owner=request.user).order_by("-created_at")
        data = ProjectDetailSerializer(qs, many=True, context={"request": request}).data
        return Response(data)

    @action(detail=False, methods=["get"], url_path="my-donations", permission_classes=[permissions.IsAuthenticated])
    def my_donations(self, request):
        donations = (
            Donation.objects.filter(donor=request.user)
            .select_related("project__category", "project__owner")
            .prefetch_related("project__pictures")[:100]
        )
        total = sum((d.amount for d in donations), Decimal("0"))
        return Response(
            {
                "total": str(total),
                "count": len(donations),
                "items": MyDonationSerializer(donations, many=True, context={"request": request}).data,
            }
        )
