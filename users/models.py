from django.contrib.auth.models import AbstractUser
from django.db import models
from django.urls import reverse

from crowdfunding_projectt.crypto import EncryptedDateField, EncryptedTextField

from .managers import CustomUserManager


class User(AbstractUser):
    # Personal details are encrypted in the database (see crowdfunding_projectt/crypto.py).
    # The phone is optional, checked by the API, and not unique: it isn't verified, so
    # "already registered" would only tell strangers who has an account here.
    phone_number = EncryptedTextField(blank=True, null=True)

    profile_picture = models.ImageField(
        upload_to='profile_pics/',
        blank=True,
        null=True,
        help_text="Upload your profile picture"
    )

    birthdate = EncryptedDateField(blank=True, null=True)
    facebook_profile = EncryptedTextField(blank=True, null=True)
    country = models.CharField(max_length=100, blank=True, null=True)
    email = models.EmailField(unique=True)

    # Additional fields for better user management
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # FIXED: Use custom manager
    objects = CustomUserManager()

    # FIXED: Set email as username field for authentication
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']  # Removed 'username'

    def __str__(self):
        return f"{self.get_full_name()} ({self.email})"

    def get_absolute_url(self):
        return reverse('users:profile')

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def user_projects(self):
        """Get all projects created by this user"""
        return self.projects.all().order_by('-created_at')

    @property
    def user_donations(self):
        """Get all donations made by this user"""
        return self.donations.all().order_by('-donation_date')

    @property
    def total_donated(self):
        """Calculate total amount donated by user"""
        from django.db.models import Sum
        total = self.donations.aggregate(total=Sum('amount'))['total']
        return total or 0

    @property
    def projects_count(self):
        """Count of projects created by user"""
        return self.projects.count()

    @property
    def donations_count(self):
        """Count of donations made by user"""
        return self.donations.count()

    class Meta:
        db_table = 'users_user'
        verbose_name = 'User'
        verbose_name_plural = 'Users'
        ordering = ['-created_at']
