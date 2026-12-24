"""Prepare a fresh deployment. Safe to run on every start: it only adds what is missing."""

import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand

from categories.models import Category

DEFAULT_CATEGORIES = ["Education", "Health", "Water", "Food & Relief", "Shelter", "Small Business", "Community"]


class Command(BaseCommand):
    help = "Create the default categories and, from ADMIN_EMAIL / ADMIN_PASSWORD, the first administrator."

    def handle(self, *args, **options):
        if not Category.objects.exists():
            for order, name in enumerate(DEFAULT_CATEGORIES):
                Category.objects.create(name=name, order=order)
            self.stdout.write("Created the default categories.")

        email = os.environ.get("ADMIN_EMAIL", "").strip()
        password = os.environ.get("ADMIN_PASSWORD", "")
        User = get_user_model()
        # An existing account is never changed or promoted, whatever the variables say.
        if not email or not password or User.objects.filter(email__iexact=email).exists():
            return
        try:
            validate_password(password)
        except ValidationError as error:
            self.stderr.write("ADMIN_PASSWORD was rejected: " + " ".join(error.messages))
            return
        User.objects.create_superuser(email=email, password=password, first_name="Ezwa", last_name="Admin")
        self.stdout.write("Created the first administrator.")
