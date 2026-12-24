from datetime import timedelta
from decimal import Decimal

from django.core.files.storage import FileSystemStorage
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from categories.models import Category
from tags.models import Tag

from .images import clean_image
from .models import Donation, Project, ProjectPicture, ProjectReport, ProjectUpdate, Rating

# Business rules, in one place so the API, the docs and the tests agree.
MIN_TARGET = Decimal("500")
MAX_TARGET = Decimal("10000000")
MIN_DAYS, MAX_DAYS = 7, 180
MAX_START_DELAY_DAYS = 90
MAX_IMAGES = 5
MAX_TAGS = 5
MIN_DONATION = Decimal("10")
MAX_DONATION = Decimal("1000000")


def on_hand(file_field) -> bool:
    """False for a photo whose file is gone: free hosting wipes the local disk on each deploy.
    Object storage keeps its files, and asking it about each one would be slow, so it's trusted."""
    if not file_field:
        return False
    storage = file_field.storage  # may be Django's lazy default_storage, which isinstance sees through
    return not isinstance(storage, FileSystemStorage) or storage.exists(file_field.name)


def absolute(request, file_field):
    if not on_hand(file_field):
        return None
    url = file_field.url
    return request.build_absolute_uri(url) if request and url.startswith("/") else url


def person(user, request):
    return {
        "id": user.id,
        "name": user.get_full_name() or user.username,
        "avatar": absolute(request, user.profile_picture),
    }


def clean_text(value: str) -> str:
    """Trim, normalise line endings, and drop control characters (keeps newlines and tabs)."""
    value = (value or "").replace("\r\n", "\n").strip()
    return "".join(ch for ch in value if ch in "\n\t" or ord(ch) >= 32)


# --- Read serializers -------------------------------------------------------


class ProjectCardSerializer(serializers.ModelSerializer):
    """The compact shape used in lists, rows and search results."""

    category = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    raised = serializers.SerializerMethodField()
    target = serializers.DecimalField(source="total_target", max_digits=12, decimal_places=2, read_only=True)
    funded_percent = serializers.SerializerMethodField()
    backers = serializers.SerializerMethodField()
    days_left = serializers.SerializerMethodField()
    status = serializers.CharField(read_only=True)
    summary = serializers.SerializerMethodField()
    owner = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()
    slug = serializers.CharField(read_only=True)

    class Meta:
        model = Project
        fields = [
            "id", "slug", "title", "summary", "category", "image", "raised", "target", "currency",
            "funded_percent", "backers", "days_left", "status", "is_featured", "owner",
            "start_time", "end_time", "rating", "created_at",
        ]  # fmt: skip

    def get_category(self, obj):
        c = obj.category
        return {"id": c.id, "name": c.name, "slug": c.slug} if c else None

    def get_image(self, obj):
        # Uses the prefetched pictures to avoid one query per card.
        pictures = [p for p in obj.pictures.all() if on_hand(p.image)]
        main = next((p for p in pictures if p.is_main), pictures[0] if pictures else None)
        return absolute(self.context.get("request"), main.image) if main else None

    def get_raised(self, obj):
        return f"{obj.total_raised:.2f}"

    def get_funded_percent(self, obj):
        return round(obj.funded_ratio * 100, 1)

    def get_backers(self, obj):
        backers = getattr(obj, "backers", None)
        return backers if backers is not None else obj.donations.values("donor").distinct().count()

    def get_days_left(self, obj):
        if obj.status != "running":
            return 0
        return max(0, (obj.end_time - timezone.now()).days)

    def get_summary(self, obj):
        if obj.summary:
            return obj.summary
        text = " ".join(obj.details.split())
        return text if len(text) <= 160 else text[:157].rsplit(" ", 1)[0] + "…"

    def get_owner(self, obj):
        return person(obj.owner, self.context.get("request"))

    def get_rating(self, obj):
        avg = getattr(obj, "rating_avg", None)
        return round(avg, 1) if avg else None


class ProjectDetailSerializer(ProjectCardSerializer):
    pictures = serializers.SerializerMethodField()
    tags = serializers.SerializerMethodField()
    rating_count = serializers.SerializerMethodField()
    viewer = serializers.SerializerMethodField()
    updates_count = serializers.SerializerMethodField()

    class Meta(ProjectCardSerializer.Meta):
        fields = ProjectCardSerializer.Meta.fields + [
            "details", "pictures", "tags", "rating_count", "viewer", "updates_count",
            "cancel_reason", "featured_status",
        ]  # fmt: skip

    def get_pictures(self, obj):
        request = self.context.get("request")
        return [{"id": p.id, "url": absolute(request, p.image), "is_main": p.is_main} for p in obj.pictures.all() if on_hand(p.image)]

    def get_tags(self, obj):
        return [t.name for t in obj.tags.all()]

    def get_rating_count(self, obj):
        count = getattr(obj, "rating_count", None)
        return count if count is not None else obj.ratings.count()

    def get_updates_count(self, obj):
        return obj.updates.count()

    def get_viewer(self, obj):
        """What the signed-in visitor may do here, so the UI never guesses."""
        user = getattr(self.context.get("request"), "user", None)
        signed_in = bool(user and user.is_authenticated)
        is_owner = signed_in and obj.owner_id == user.id
        has_donated = signed_in and obj.donations.filter(donor=user).exists()
        my_rating = obj.ratings.filter(user=user).values_list("rating", flat=True).first() if signed_in else None
        return {
            "signed_in": signed_in,
            "is_owner": is_owner,
            "has_donated": has_donated,
            "my_rating": my_rating,
            "can_donate": signed_in and not is_owner and obj.status == "running",
            "can_rate": has_donated and not is_owner,
            "can_cancel": is_owner and obj.can_be_cancelled,
            "can_edit": is_owner and obj.status in ("upcoming", "running"),
            "can_post_update": is_owner and obj.status != "hidden",
            "can_request_featured": is_owner
            and obj.status in ("upcoming", "running")
            and obj.featured_status in (Project.FEATURED_NONE, Project.FEATURED_DECLINED),
            "has_reported": signed_in and obj.reports.filter(reporter=user).exists(),
        }

    def to_representation(self, obj):
        data = super().to_representation(obj)
        viewer = data["viewer"]
        if not viewer["is_owner"]:
            data.pop("featured_status")  # internal to the owner and moderators
        return data


class BackerSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    avatar = serializers.SerializerMethodField()

    class Meta:
        model = Donation
        fields = ["id", "name", "avatar", "amount", "message", "donation_date"]

    def get_name(self, obj):
        return "Anonymous" if obj.is_anonymous else (obj.donor.get_full_name() or obj.donor.username)

    def get_avatar(self, obj):
        return None if obj.is_anonymous else absolute(self.context.get("request"), obj.donor.profile_picture)


class MyDonationSerializer(serializers.ModelSerializer):
    project = serializers.SerializerMethodField()

    class Meta:
        model = Donation
        fields = ["id", "amount", "message", "is_anonymous", "donation_date", "project"]

    def get_project(self, obj):
        return ProjectCardSerializer(obj.project, context=self.context).data


class ProjectUpdateSerializer(serializers.ModelSerializer):
    title = serializers.CharField(min_length=3, max_length=120)
    body = serializers.CharField(min_length=10, max_length=5000)

    class Meta:
        model = ProjectUpdate
        fields = ["id", "title", "body", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_title(self, value):
        return clean_text(value)

    def validate_body(self, value):
        return clean_text(value)


# --- Write serializers ------------------------------------------------------


class ProjectWriteSerializer(serializers.ModelSerializer):
    title = serializers.CharField(min_length=5, max_length=120)
    summary = serializers.CharField(max_length=160, required=False, allow_blank=True)
    details = serializers.CharField(min_length=100, max_length=10000)
    category = serializers.SlugRelatedField(slug_field="slug", queryset=Category.objects.filter(is_active=True))
    total_target = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=MIN_TARGET, max_value=MAX_TARGET)
    tags = serializers.ListField(
        child=serializers.RegexField(r"^[\w\- ]{2,30}$", error_messages={"invalid": "Tags use 2–30 letters, numbers, spaces or hyphens."}),
        required=False,
        max_length=MAX_TAGS,
    )
    images = serializers.ListField(child=serializers.FileField(), required=False, write_only=True, max_length=MAX_IMAGES)
    remove_images = serializers.ListField(child=serializers.IntegerField(), required=False, write_only=True)

    class Meta:
        model = Project
        fields = [
            "title", "summary", "details", "category", "total_target", "currency",
            "start_time", "end_time", "tags", "images", "remove_images",
        ]  # fmt: skip

    def validate_title(self, value):
        value = " ".join(clean_text(value).split())
        if len(value) < 5:
            raise serializers.ValidationError("Use at least 5 characters.")
        return value

    def validate_summary(self, value):
        return " ".join(clean_text(value).split())

    def validate_details(self, value):
        value = clean_text(value)
        if len(value) < 100:
            raise serializers.ValidationError("Tell people more: the story needs at least 100 characters.")
        return value

    def validate_tags(self, value):
        seen = []
        for tag in value:
            tag = " ".join(tag.lower().split())
            if tag not in seen:
                seen.append(tag)
        return seen

    def validate_images(self, value):
        return [clean_image(upload) for upload in value]

    def validate(self, attrs):
        instance = self.instance
        now = timezone.now()
        start = attrs.get("start_time", instance.start_time if instance else None)
        end = attrs.get("end_time", instance.end_time if instance else None)
        errors = {}

        if instance is None:
            if start is None:
                errors["start_time"] = "Choose a start date."
            elif start < now - timedelta(days=1):
                errors["start_time"] = "The campaign can't start in the past."
            elif start > now + timedelta(days=MAX_START_DELAY_DAYS):
                errors["start_time"] = f"Start within the next {MAX_START_DELAY_DAYS} days."
            if not attrs.get("images"):
                errors["images"] = "Add at least one photo. Campaigns with photos raise far more."
        else:
            if "start_time" in attrs and attrs["start_time"] != instance.start_time and instance.start_time <= now:
                errors["start_time"] = "The start date can't change after the campaign has started."
            if "total_target" in attrs and attrs["total_target"] < instance.total_raised:
                errors["total_target"] = "The goal can't be lower than what has already been raised."
            if "end_time" in attrs and attrs["end_time"] < instance.end_time and instance.total_raised > 0:
                errors["end_time"] = "Backers have already given, so the campaign can be extended but not shortened."
            kept = [p for p in instance.pictures.all() if on_hand(p.image) and p.id not in attrs.get("remove_images", [])]
            current = len(kept) + len(attrs.get("images", []))
            if current > MAX_IMAGES:
                errors["images"] = f"A campaign can have at most {MAX_IMAGES} photos."
            if current < 1 and attrs.get("remove_images"):  # lost files alone must not block other edits
                errors["images"] = "Keep at least one photo."

        if start and end and "start_time" not in errors:
            length = end - start
            if length < timedelta(days=MIN_DAYS):
                errors["end_time"] = f"Campaigns run for at least {MIN_DAYS} days."
            elif length > timedelta(days=MAX_DAYS):
                errors["end_time"] = f"Campaigns run for at most {MAX_DAYS} days."
        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def _save_tags(self, project, names):
        project.tags.set([Tag.objects.get_or_create(name=name)[0] for name in names])

    def _add_images(self, project, files):
        has_main = project.pictures.filter(is_main=True).exists()
        start = project.pictures.count()
        for i, content in enumerate(files):
            picture = ProjectPicture.objects.create(image=content, is_main=not has_main and i == 0, order=start + i)
            project.pictures.add(picture)

    @transaction.atomic
    def create(self, validated):
        tags = validated.pop("tags", [])
        images = validated.pop("images", [])
        validated.pop("remove_images", None)
        project = Project.objects.create(owner=self.context["request"].user, **validated)
        self._save_tags(project, tags)
        self._add_images(project, images)
        return project

    @transaction.atomic
    def update(self, project, validated):
        tags = validated.pop("tags", None)
        images = validated.pop("images", [])
        remove = validated.pop("remove_images", [])
        if images:  # new photos take the place of lost ones
            remove = [*remove, *(p.id for p in project.pictures.all() if not on_hand(p.image))]
        for field, value in validated.items():
            setattr(project, field, value)
        project.save()
        if tags is not None:
            self._save_tags(project, tags)
        if remove:
            doomed = project.pictures.filter(id__in=remove)
            for picture in doomed:
                picture.image.delete(save=False)
            doomed.delete()
            # Ask the database, not the photos loaded earlier: those still include the deleted ones.
            first = project.pictures.order_by("order").first()
            if first and not project.pictures.filter(is_main=True).exists():
                first.is_main = True
                first.save(update_fields=["is_main"])
        self._add_images(project, images)
        return project


class DonateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=MIN_DONATION, max_value=MAX_DONATION)
    message = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    is_anonymous = serializers.BooleanField(required=False, default=False)

    def validate_message(self, value):
        return clean_text(value)


class RateSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    review = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class ReportSerializer(serializers.ModelSerializer):
    description = serializers.CharField(min_length=10, max_length=1000)

    class Meta:
        model = ProjectReport
        fields = ["report_type", "description"]

    def validate_description(self, value):
        return clean_text(value)


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
