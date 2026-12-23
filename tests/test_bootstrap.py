import os
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from categories.models import Category


def run(**env):
    with patch.dict(os.environ, env):
        call_command("bootstrap", stdout=StringIO(), stderr=StringIO())


class BootstrapTests(TestCase):
    def test_creates_categories_and_admin_once(self):
        env = {"ADMIN_EMAIL": "boss@example.com", "ADMIN_PASSWORD": "Tall-River-4821"}
        run(**env)
        count = Category.objects.count()
        run(**env)
        self.assertGreater(count, 0)
        self.assertEqual(Category.objects.count(), count)
        self.assertTrue(get_user_model().objects.get(email="boss@example.com").is_superuser)

    def test_never_promotes_an_existing_account(self):
        get_user_model().objects.create_user(email="boss@example.com", password="Tall-River-4821")
        run(ADMIN_EMAIL="boss@example.com", ADMIN_PASSWORD="Other-River-4821")
        user = get_user_model().objects.get(email="boss@example.com")
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password("Tall-River-4821"))

    def test_refuses_a_weak_admin_password(self):
        run(ADMIN_EMAIL="boss@example.com", ADMIN_PASSWORD="password")
        self.assertFalse(get_user_model().objects.exists())
