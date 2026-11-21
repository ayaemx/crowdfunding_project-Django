import io
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from categories.models import Category
from projects.models import Donation, Project, ProjectPicture

User = get_user_model()
PASSWORD = "Correct-horse-battery-9"


def make_user(email="user@example.test", staff=False, active=True, **extra):
    user = User.objects.create_user(
        email=email, password=PASSWORD, first_name=extra.pop("first_name", "Test"),
        last_name=extra.pop("last_name", "User"), username=email.split("@")[0], is_active=active, **extra,
    )  # fmt: skip
    if staff:
        user.is_staff = True
        user.save(update_fields=["is_staff"])
    return user


def client_for(user=None):
    """API client that behaves like the browser app: session cookie + CSRF header."""
    client = APIClient(enforce_csrf_checks=True)
    if user:
        client.force_login(user)
    client.get("/api/auth/session/")
    token = client.cookies.get("csrftoken")
    if token:
        client.credentials(HTTP_X_CSRFTOKEN=token.value)
    return client


def image_file(name="photo.jpg", size=(800, 600), fmt="JPEG", exif_gps=False):
    buffer = io.BytesIO()
    image = Image.new("RGB", size, (120, 160, 90))
    kwargs = {}
    if exif_gps:
        exif = Image.Exif()
        exif[0x010F] = "PhoneMaker"  # Make
        kwargs["exif"] = exif
    image.save(buffer, format=fmt, **kwargs)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{fmt.lower()}")


def category(name="Education"):
    return Category.objects.get_or_create(name=name)[0]


def make_project(owner, *, starts_in_days=-1, days=30, target="10000", raised=None, **extra):
    now = timezone.now()
    project = Project.objects.create(
        owner=owner,
        title=extra.pop("title", "Solar lights for a village school"),
        details=extra.pop("details", "A detailed story about the campaign. " * 6),
        category=extra.pop("category", category()),
        total_target=Decimal(target),
        start_time=now + timedelta(days=starts_in_days),
        end_time=now + timedelta(days=starts_in_days + days),
        **extra,
    )
    picture = ProjectPicture.objects.create(image=image_file(), is_main=True)
    project.pictures.add(picture)
    if raised:
        donor = make_user(f"donor{Project.objects.count()}{Donation.objects.count()}@example.test")
        Donation.objects.create(project=project, donor=donor, amount=Decimal(raised))
    return project


def valid_payload(**overrides):
    now = timezone.now()
    data = {
        "title": "Clean water for three villages",
        "summary": "Wells and filters for 600 families in Minya.",
        "details": "We will drill three wells and install filters. " * 5,
        "category": category().slug,
        "total_target": "50000",
        "start_time": (now + timedelta(hours=1)).isoformat(),
        "end_time": (now + timedelta(days=30)).isoformat(),
        "tags": ["water", "Health"],
        "images": [image_file()],
    }
    data.update(overrides)
    return data
