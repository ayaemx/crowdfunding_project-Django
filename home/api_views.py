from datetime import timedelta

from django.db.models import Count, F, Sum
from django.utils import timezone
from rest_framework import permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from projects.api_views import base_queryset
from projects.management.commands.demo_data import DOMAIN as DEMO_DOMAIN
from projects.models import Donation, Project
from projects.serializers import ProjectCardSerializer


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def home(request):
    """Everything the home page needs in one request. All numbers are real."""
    now = timezone.now()
    running = base_queryset().running()
    ctx = {"request": request}

    def cards(qs, n=8):
        return ProjectCardSerializer(qs[:n], many=True, context=ctx).data

    public_donations = Donation.objects.filter(project__is_hidden=False, project__currency=Project.EGP)
    stats = public_donations.aggregate(raised=Sum("amount"), backers=Count("donor", distinct=True))

    data = {
        "featured": cards(running.filter(is_featured=True).order_by("-backers", "-created_at"), 5),
        "ending_soon": cards(running.filter(end_time__lte=now + timedelta(days=10)).order_by("end_time")),
        "newest": cards(running.order_by("-created_at")),
        "nearly_funded": cards(running.order_by("-raised")),  # re-sorted below by percent
        "stats": {
            "raised": f"{stats['raised'] or 0:.2f}",
            "backers": stats["backers"] or 0,
            "campaigns": Project.objects.public().filter(is_active=True).count(),
            "funded": base_queryset().public().filter(raised__gte=F("total_target")).count(),
        },
        "has_demo_data": Project.objects.public().filter(owner__email__endswith=f"@{DEMO_DOMAIN}").exists(),
    }
    data["nearly_funded"] = sorted(
        (c for c in data["nearly_funded"] if c["funded_percent"] < 100), key=lambda c: -c["funded_percent"]
    )[:8]

    if request.user.is_authenticated:
        # "For you": running campaigns in categories this person has backed before.
        backed = (
            Donation.objects.filter(donor=request.user)
            .values_list("project__category", flat=True)
            .distinct()
        )
        picks = running.filter(category__in=list(backed)).exclude(donations__donor=request.user).exclude(owner=request.user)
        data["for_you"] = cards(picks.order_by("-backers"), 8)
    return Response(data)

