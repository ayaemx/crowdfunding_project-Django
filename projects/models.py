from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone
from django.utils.text import slugify


class ProjectPicture(models.Model):
    image = models.ImageField(upload_to="project_pictures/")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_main = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-is_main", "order", "uploaded_at"]

    def __str__(self):
        return f"Picture {self.id} ({'main' if self.is_main else 'additional'})"


class ProjectQuerySet(models.QuerySet):
    def public(self):
        """What visitors may see: not hidden by a moderator."""
        return self.filter(is_hidden=False)

    def running(self):
        now = timezone.now()
        return self.public().filter(is_active=True, start_time__lte=now, end_time__gte=now)

    def with_stats(self):
        """Totals as subqueries: joining donations and ratings together would
        multiply rows and inflate the sums."""
        donations = Donation.objects.filter(project=models.OuterRef("pk")).values("project")
        ratings = Rating.objects.filter(project=models.OuterRef("pk")).values("project")
        money = models.DecimalField(max_digits=14, decimal_places=2)
        return self.annotate(
            raised=models.functions.Coalesce(
                models.Subquery(donations.annotate(t=Sum("amount")).values("t")[:1], output_field=money),
                models.Value(Decimal("0")),
                output_field=money,
            ),
            backers=models.functions.Coalesce(
                models.Subquery(donations.annotate(c=models.Count("donor", distinct=True)).values("c")[:1]),
                models.Value(0),
            ),
            rating_avg=models.Subquery(
                ratings.annotate(a=models.Avg("rating")).values("a")[:1], output_field=models.FloatField()
            ),
            rating_count=models.functions.Coalesce(
                models.Subquery(ratings.annotate(c=models.Count("id")).values("c")[:1]), models.Value(0)
            ),
        )


class Project(models.Model):
    USD, EUR, EGP = "USD", "EUR", "EGP"
    CURRENCY_CHOICES = [(USD, "US Dollar"), (EUR, "Euro"), (EGP, "Egyptian Pound")]

    FEATURED_NONE, FEATURED_REQUESTED, FEATURED_APPROVED, FEATURED_DECLINED = "none", "requested", "approved", "declined"
    FEATURED_CHOICES = [
        (FEATURED_NONE, "Not requested"),
        (FEATURED_REQUESTED, "Requested"),
        (FEATURED_APPROVED, "Approved"),
        (FEATURED_DECLINED, "Declined"),
    ]

    title = models.CharField(max_length=200)
    summary = models.CharField(max_length=200, blank=True, default="", help_text="One line shown on cards")
    details = models.TextField()
    category = models.ForeignKey(
        "categories.Category", on_delete=models.SET_NULL, null=True, blank=True, related_name="projects"
    )
    pictures = models.ManyToManyField(ProjectPicture, blank=True, related_name="projects")
    total_target = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, choices=CURRENCY_CHOICES, default=EGP)
    tags = models.ManyToManyField("tags.Tag", blank=True, related_name="projects")
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="projects")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Only moderators set is_featured; owners can only *request* it.
    is_featured = models.BooleanField(default=False)
    featured_status = models.CharField(max_length=10, choices=FEATURED_CHOICES, default=FEATURED_NONE)

    # is_active=False means the owner cancelled the campaign.
    is_active = models.BooleanField(default=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=500, blank=True, default="")

    is_hidden = models.BooleanField(default=False, help_text="Hidden from the public by a moderator")
    hidden_reason = models.CharField(max_length=500, blank=True, default="")

    objects = ProjectQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["is_hidden", "is_active", "end_time"]),
            models.Index(fields=["featured_status"]),
        ]
        # The last line of defence: true whichever code path, script or admin page writes.
        constraints = [
            models.CheckConstraint(condition=models.Q(total_target__gt=0), name="project_target_positive"),
            models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")), name="project_ends_after_it_starts"
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def slug(self) -> str:
        """Readable part of the address: /campaigns/12-clean-water. The id decides which
        campaign it is, so a renamed campaign keeps working under its old links."""
        return slugify(self.title, allow_unicode=True)[:70].strip("-")

    @property
    def total_raised(self) -> Decimal:
        raised = getattr(self, "raised", None)
        if raised is None:
            raised = self.donations.aggregate(total=Sum("amount"))["total"] or Decimal("0")
        return raised

    @property
    def funded_ratio(self) -> float:
        return float(self.total_raised / self.total_target) if self.total_target else 0.0

    @property
    def status(self) -> str:
        """One word the UI can rely on: hidden, cancelled, upcoming, running or ended."""
        now = timezone.now()
        if self.is_hidden:
            return "hidden"
        if not self.is_active:
            return "cancelled"
        if now < self.start_time:
            return "upcoming"
        if now > self.end_time:
            return "ended"
        return "running"

    @property
    def can_be_cancelled(self) -> bool:
        """Owners may cancel only while under 25% funded (project brief rule)."""
        return self.is_active and self.funded_ratio < 0.25

    @property
    def main_picture(self):
        return self.pictures.filter(is_main=True).first() or self.pictures.first()


class Donation(models.Model):
    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="donations")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="donations")
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(1)])
    donation_date = models.DateTimeField(auto_now_add=True)
    message = models.TextField(blank=True, null=True, max_length=500)
    is_anonymous = models.BooleanField(default=False)
    # Sent by the app with each donation attempt, so a double click or a retry after a
    # lost connection is recognised instead of donating twice.
    idempotency_key = models.CharField(max_length=64, null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-donation_date"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="donation_amount_positive"),
            models.UniqueConstraint(fields=["donor", "idempotency_key"], name="donation_once_per_key"),
        ]
        indexes = [
            # Holds everything the totals need, so Postgres sums a campaign from the index alone.
            models.Index(fields=["project"], include=["amount", "donor"], name="donation_totals"),
        ]

    def __str__(self):
        return f"{self.amount} to {self.project_id} by {self.donor_id}"


class Rating(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ratings")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="ratings")
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    review = models.TextField(blank=True, null=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("user", "project")
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name="rating_one_to_five"),
        ]

    def __str__(self):
        return f"{self.rating}/5 for {self.project_id}"


class ProjectUpdate(models.Model):
    """News the campaign owner posts for backers (progress, thank-yous, milestones)."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="updates")
    title = models.CharField(max_length=120)
    body = models.TextField(max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class ProjectReport(models.Model):
    REPORT_TYPES = [
        ("inappropriate_content", "Inappropriate content"),
        ("spam", "Spam"),
        ("fraud", "Fraud or scam"),
        ("copyright", "Copyright violation"),
        ("harassment", "Harassment"),
        ("other", "Other"),
    ]
    STATUS_OPEN, STATUS_DISMISSED, STATUS_ACTIONED = "open", "dismissed", "actioned"
    STATUS_CHOICES = [(STATUS_OPEN, "Open"), (STATUS_DISMISSED, "Dismissed"), (STATUS_ACTIONED, "Action taken")]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="project_reports")
    report_type = models.CharField(max_length=50, choices=REPORT_TYPES)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_reviewed = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_OPEN)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("reporter", "project")
        ordering = ["-created_at"]

    def __str__(self):
        return f"Report on {self.project_id} ({self.report_type})"
