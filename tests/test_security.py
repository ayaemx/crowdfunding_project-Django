"""Regression tests for the problems found in the v1 review (see SECURITY.md).

Each test names the original problem. All of these failed on v1.
"""

from datetime import timedelta
from decimal import Decimal

from django.core import mail
from django.test import TestCase
from django.utils import timezone
from PIL import Image

from projects.models import Donation, Project, ProjectPicture

from .helpers import PASSWORD, client_for, image_file, make_project, make_user, valid_payload


class OwnershipTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.test")
        self.other = make_user("other@example.test")
        self.project = make_project(self.owner)

    def test_v1_any_user_could_edit_someone_elses_project(self):
        response = client_for(self.other).patch(f"/api/projects/{self.project.id}/", {"title": "Hijacked title"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.project.refresh_from_db()
        self.assertNotEqual(self.project.title, "Hijacked title")

    def test_v1_any_user_could_delete_someone_elses_project(self):
        response = client_for(self.other).delete(f"/api/projects/{self.project.id}/")
        self.assertEqual(response.status_code, 405)  # no delete at all: donations are never destroyed
        self.assertTrue(Project.objects.filter(id=self.project.id).exists())

    def test_owner_can_edit_their_own_project(self):
        response = client_for(self.owner).patch(f"/api/projects/{self.project.id}/", {"title": "A clearer title"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["title"], "A clearer title")

    def test_v1_creators_could_feature_their_own_project(self):
        client = client_for(self.owner)
        created = client.post("/api/projects/", valid_payload(is_featured="true"), format="multipart")
        self.assertEqual(created.status_code, 201, created.content)
        self.assertFalse(Project.objects.get(id=created.json()["id"]).is_featured)
        client.patch(f"/api/projects/{self.project.id}/", {"is_featured": True}, format="json")
        self.project.refresh_from_db()
        self.assertFalse(self.project.is_featured)

    def test_hidden_projects_are_invisible_to_the_public_but_not_to_the_owner(self):
        self.project.is_hidden = True
        self.project.save()
        self.assertEqual(client_for().get(f"/api/projects/{self.project.id}/").status_code, 404)
        self.assertEqual(client_for(self.other).get(f"/api/projects/{self.project.id}/").status_code, 404)
        self.assertEqual(client_for(self.owner).get(f"/api/projects/{self.project.id}/").status_code, 200)
        listed = client_for().get("/api/projects/").json()["results"]
        self.assertNotIn(self.project.id, [p["id"] for p in listed])


class DonationRuleTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.test")
        self.donor = make_user("donor@example.test")
        self.project = make_project(self.owner, target="1000")

    def donate(self, amount, project=None, user=None):
        project = project or self.project
        return client_for(user or self.donor).post(f"/api/projects/{project.id}/donate/", {"amount": amount}, format="json")

    def test_v1_anonymous_donation_crashed_the_server(self):
        response = client_for().post(f"/api/projects/{self.project.id}/donate/", {"amount": "50"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Donation.objects.count(), 0)

    def test_v1_donations_accepted_before_the_campaign_started(self):
        upcoming = make_project(self.owner, starts_in_days=3)
        response = self.donate("50", upcoming)
        self.assertEqual(response.status_code, 400)
        self.assertIn("hasn't started", response.json()["error"]["message"])

    def test_donations_rejected_after_the_campaign_ended_or_was_cancelled(self):
        ended = make_project(self.owner, starts_in_days=-40, days=10)
        self.assertEqual(self.donate("50", ended).status_code, 400)
        self.project.is_active = False
        self.project.save()
        self.assertEqual(self.donate("50").status_code, 400)

    def test_v1_tiny_amounts_were_stored_as_zero(self):
        for amount in ["0.001", "0", "-5", "9.99", "abc", "1e9", "50.123"]:
            self.assertEqual(self.donate(amount).status_code, 400, amount)
        self.assertEqual(Donation.objects.count(), 0)

    def test_v1_unbounded_amounts(self):
        self.assertEqual(self.donate("99999999.99").status_code, 400)

    def test_a_valid_donation_is_recorded_and_totals_update(self):
        response = self.donate("250.50")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["project"]["raised"], "250.50")
        self.assertEqual(response.json()["project"]["funded_percent"], 25.1)

    def test_owners_cannot_donate_to_their_own_campaign(self):
        self.assertEqual(self.donate("50", user=self.owner).status_code, 400)

    def test_hidden_campaigns_cannot_receive_donations(self):
        self.project.is_hidden = True
        self.project.save()
        self.assertEqual(self.donate("50").status_code, 404)


class ProjectValidationTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client = client_for(self.user)

    def create(self, **overrides):
        return self.client.post("/api/projects/", valid_payload(**overrides), format="multipart")

    def test_a_valid_campaign_is_created_with_tags_and_a_main_photo(self):
        response = self.create()
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertEqual(body["owner"]["name"], "Test User")
        self.assertEqual(sorted(body["tags"]), ["health", "water"])
        self.assertTrue(body["image"])

    def test_v1_campaigns_could_be_created_entirely_in_the_past(self):
        now = timezone.now()
        response = self.create(start_time=(now - timedelta(days=400)).isoformat(), end_time=(now - timedelta(days=300)).isoformat())
        self.assertEqual(response.status_code, 400)
        self.assertIn("start_time", response.json()["error"]["fields"])

    def test_duration_limits(self):
        now = timezone.now()
        short = self.create(end_time=(now + timedelta(days=3)).isoformat())
        long = self.create(end_time=(now + timedelta(days=400)).isoformat())
        self.assertEqual(short.status_code, 400)
        self.assertEqual(long.status_code, 400)

    def test_goal_and_text_limits(self):
        self.assertEqual(self.create(total_target="50").status_code, 400)
        self.assertEqual(self.create(total_target="900000000").status_code, 400)
        self.assertEqual(self.create(title="Hi").status_code, 400)
        self.assertEqual(self.create(details="Too short.").status_code, 400)
        self.assertEqual(self.create(tags=["ok", "<script>"]).status_code, 400)
        self.assertEqual(self.create(tags=[f"tag{i}" for i in range(6)]).status_code, 400)

    def test_a_photo_is_required(self):
        payload = valid_payload()
        payload.pop("images")
        self.assertEqual(self.client.post("/api/projects/", payload, format="multipart").status_code, 400)

    def test_non_images_and_disguised_files_are_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        fake = SimpleUploadedFile("photo.jpg", b"<?php echo 'hi'; ?>", content_type="image/jpeg")
        response = self.create(images=[fake])
        self.assertEqual(response.status_code, 400)
        tiny = image_file(size=(50, 50))
        self.assertEqual(self.create(images=[tiny]).status_code, 400)

    def test_uploads_are_reencoded_without_metadata_and_renamed(self):
        response = self.create(images=[image_file(name="../../etc/passwd.png", fmt="PNG", exif_gps=True)])
        self.assertEqual(response.status_code, 201, response.content)
        picture = ProjectPicture.objects.latest("id")
        self.assertRegex(picture.image.name, r"^project_pictures/[0-9a-f]{32}(_\w+)?\.jpg$")
        with Image.open(picture.image) as stored:
            self.assertEqual(stored.format, "JPEG")
            self.assertEqual(len(stored.getexif()), 0)

    def test_goal_cannot_drop_below_what_was_raised(self):
        project = make_project(self.user, target="10000", raised="6000")
        response = self.client.patch(f"/api/projects/{project.id}/", {"total_target": "5000"}, format="json")
        self.assertEqual(response.status_code, 400)


class DetailTotalsTests(TestCase):
    def test_v1_project_page_showed_zero_raised_and_unknown_creator(self):
        owner = make_user("owner@example.test", first_name="Mona", last_name="Hassan")
        project = make_project(owner, target="1000", raised="400")
        body = client_for().get(f"/api/projects/{project.id}/").json()
        self.assertEqual(body["raised"], "400.00")
        self.assertEqual(body["funded_percent"], 40.0)
        self.assertEqual(body["backers"], 1)
        self.assertEqual(body["owner"]["name"], "Mona Hassan")

    def test_totals_are_not_inflated_by_ratings(self):
        owner = make_user("owner@example.test")
        project = make_project(owner, target="1000")
        from projects.models import Rating

        for i in range(3):
            donor = make_user(f"d{i}@example.test")
            Donation.objects.create(project=project, donor=donor, amount=Decimal("100"))
            Rating.objects.create(project=project, user=donor, rating=5)
        body = client_for().get(f"/api/projects/{project.id}/").json()
        self.assertEqual(body["raised"], "300.00")
        self.assertEqual(body["backers"], 3)


class AccountTests(TestCase):
    def test_v1_open_debug_endpoint_is_gone(self):
        self.assertEqual(client_for().get("/api/projects/debug_activity/").status_code, 404)

    def test_v1_login_revealed_which_emails_have_accounts(self):
        make_user("known@example.test")
        make_user("sleepy@example.test", active=False)
        client = client_for()
        unknown = client.post("/api/auth/login/", {"email": "nobody@example.test", "password": "wrong-pass-123"}, format="json")
        wrong = client.post("/api/auth/login/", {"email": "known@example.test", "password": "wrong-pass-123"}, format="json")
        inactive_wrong = client.post("/api/auth/login/", {"email": "sleepy@example.test", "password": "wrong-pass-123"}, format="json")
        self.assertEqual(unknown.status_code, wrong.status_code)
        self.assertEqual(unknown.json(), wrong.json())
        self.assertEqual(inactive_wrong.json(), wrong.json())

    def test_registration_does_not_reveal_existing_accounts_and_requires_activation(self):
        make_user("taken@example.test")
        client = client_for()
        payload = {"first_name": "Aya", "last_name": "Emad", "email": "taken@example.test", "password": PASSWORD}
        taken = client.post("/api/auth/register/", payload, format="json")
        fresh = client.post("/api/auth/register/", {**payload, "email": "new@example.test"}, format="json")
        self.assertEqual(taken.status_code, fresh.status_code)
        self.assertEqual(taken.json(), fresh.json())
        self.assertEqual(len(mail.outbox), 1)  # only the new address gets an email
        login = client.post("/api/auth/login/", {"email": "new@example.test", "password": PASSWORD}, format="json")
        self.assertEqual(login.status_code, 403)
        self.assertEqual(login.json()["error"]["code"], "inactive")

    def test_activation_link_activates_and_signs_in(self):
        client = client_for()
        client.post(
            "/api/auth/register/",
            {"first_name": "Aya", "last_name": "Emad", "email": "new@example.test", "password": PASSWORD},
            format="json",
        )
        link = next(line for line in mail.outbox[0].body.splitlines() if "/activate?" in line)
        query = dict(part.split("=", 1) for part in link.split("?", 1)[1].split("&"))
        response = client.post("/api/auth/activate/", query, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["user"]["email"], "new@example.test")
        again = client_for().post("/api/auth/activate/", query, format="json")
        self.assertEqual(again.status_code, 400)  # links work once

    def test_weak_passwords_are_rejected(self):
        response = client_for().post(
            "/api/auth/register/",
            {"first_name": "Aya", "last_name": "Emad", "email": "new@example.test", "password": "password1"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.json()["error"]["fields"])

    def test_writes_without_a_csrf_token_are_refused(self):
        user = make_user()
        from rest_framework.test import APIClient

        client = APIClient(enforce_csrf_checks=True)
        client.force_login(user)
        response = client.patch("/api/auth/me/", {"first_name": "Mallory"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_session_cookie_is_httponly(self):
        user = make_user()
        response = client_for().post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.cookies["sessionid"]["httponly"])
        self.assertEqual(response.cookies["sessionid"]["samesite"], "Lax")

    def test_password_reset_answers_the_same_for_unknown_emails(self):
        make_user("known@example.test")
        client = client_for()
        a = client.post("/api/auth/password-reset/", {"email": "known@example.test"}, format="json")
        b = client.post("/api/auth/password-reset/", {"email": "nobody@example.test"}, format="json")
        self.assertEqual(a.json(), b.json())
        self.assertEqual(len(mail.outbox), 1)


class RateLimitTests(TestCase):
    def test_v1_unlimited_password_guessing(self):
        from unittest import mock

        from django.core.cache import cache
        from rest_framework.throttling import ScopedRateThrottle

        cache.clear()
        self.enterContext(mock.patch.object(ScopedRateThrottle, "THROTTLE_RATES", {"login": "5/min"}))
        make_user("target@example.test")
        client = client_for()
        codes = [
            client.post("/api/auth/login/", {"email": "target@example.test", "password": f"guess-{i}-xx"}, format="json").status_code
            for i in range(7)
        ]
        self.assertEqual(codes[-1], 429)


class HeaderTests(TestCase):
    def test_security_headers(self):
        response = client_for().get("/api/projects/")
        self.assertIn("default-src 'self'", response["Content-Security-Policy"])
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Cache-Control"], "no-store")

    def test_errors_never_leak_internals(self):
        response = client_for().get("/api/projects/999999/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(set(response.json()["error"]), {"code", "message"})
