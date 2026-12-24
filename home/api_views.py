import hashlib
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db.models import Count, ExpressionWrapper, F, FloatField, Max, Sum
from django.utils import timezone
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from projects.api_views import base_queryset
from projects.management.commands.demo_data import DOMAIN as DEMO_DOMAIN
from projects.models import Donation, Project, Rating
from projects.serializers import ProjectCardSerializer


def fingerprint():
    """Changes whenever something the home page shows changes, for the price of three small
    queries. The cached copy is stored under it, so there is nothing to invalidate, and a
    new donation shows at once. HOME_CACHE_SECONDS only bounds what it can't see (a renamed
    category, a campaign whose time ran out)."""
    projects = Project.objects.aggregate(n=Count("id"), at=Max("updated_at"))
    donations = Donation.objects.aggregate(n=Count("id"), last=Max("id"))
    ratings = Rating.objects.aggregate(n=Count("id"), at=Max("updated_at"))
    return hashlib.sha256(repr((projects, donations, ratings)).encode()).hexdigest()[:24]


def shared_part(request):
    """The part that is the same for every visitor."""
    if not settings.HOME_CACHE_SECONDS:
        return build(request)
    key = f"home:{request.get_host()}:{fingerprint()}"
    data = cache.get(key)
    if data is None:
        data = build(request)
        cache.set(key, data, settings.HOME_CACHE_SECONDS)
    return dict(data)


def build(request):
    now = timezone.now()
    running = base_queryset().running()
    ctx = {"request": request}

    def cards(qs, n=8):
        return ProjectCardSerializer(qs[:n], many=True, context=ctx).data

    public_donations = Donation.objects.filter(project__is_hidden=False, project__currency=Project.EGP)
    stats = public_donations.aggregate(raised=Sum("amount"), backers=Count("donor", distinct=True))

    return {
        "featured": cards(running.filter(is_featured=True).order_by("-backers", "-created_at"), 5),
        "ending_soon": cards(running.filter(end_time__lte=now + timedelta(days=10)).order_by("end_time")),
        "newest": cards(running.order_by("-created_at")),
        "nearly_funded": cards(
            running.filter(raised__lt=F("total_target")).order_by(
                ExpressionWrapper(F("raised") / F("total_target"), output_field=FloatField()).desc()
            )
        ),
        "stats": {
            "raised": f"{stats['raised'] or 0:.2f}",
            "backers": stats["backers"] or 0,
            "campaigns": Project.objects.public().filter(is_active=True).count(),
            "funded": base_queryset().public().filter(raised__gte=F("total_target")).count(),
        },
        "has_demo_data": Project.objects.public().filter(owner__email__endswith=f"@{DEMO_DOMAIN}").exists(),
    }


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def home(request):
    """Everything the home page needs in one request. All numbers are real."""
    data = shared_part(request)
    if request.user.is_authenticated:
        # "For you": running campaigns in categories this person has backed before.
        backed = (
            Donation.objects.filter(donor=request.user)
            .values_list("project__category", flat=True)
            .distinct()
        )
        running = base_queryset().running()
        picks = running.filter(category__in=list(backed)).exclude(donations__donor=request.user).exclude(owner=request.user)
        data["for_you"] = ProjectCardSerializer(
            picks.order_by("-backers")[:8], many=True, context={"request": request}
        ).data
    return Response(data)

