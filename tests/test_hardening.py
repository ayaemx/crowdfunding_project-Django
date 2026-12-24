"""Weak points found in the December 2026 review, and the rules that keep them closed."""

import time
from unittest.mock import patch

from django.contrib.auth.hashers import make_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils.http import urlsafe_base64_encode
from rest_framework.exceptions import ValidationError
from rest_framework.throttling import SimpleRateThrottle

from projects.images import clean_image
from projects.models import Donation, Rating

from .helpers import PASSWORD, User, client_for, image_file, make_project, make_user

INJECTIONS = ["' OR 1=1 --", "'; DROP TABLE users_user; --", "1 UNION SELECT email FROM users_user", "%' AND 1=CAST((SELECT password FROM users_user LIMIT 1) AS int) --"]


class SpoofedAddressTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def attempts(self, header, n=8):
        client = client_for()
        codes = []
        with patch.object(SimpleRateThrottle, "THROTTLE_RATES", {**SimpleRateThrottle.THROTTLE_RATES, "login": "5/min"}):
            for i in range(n):
                body = {"email": f"nobody{i}@example.test", "password": "wrong"}
                codes.append(client.post("/api/auth/login/", body, format="json", **header(i)).status_code)
        return codes

    def test_a_made_up_forwarded_address_does_not_reset_the_login_limit(self):
        self.assertIn(429, self.attempts(lambda i: {"HTTP_X_FORWARDED_FOR": f"203.0.113.{i}"}))

    @override_settings(CLIENT_IP_HEADER="CF-Connecting-IP")
    def test_different_visitors_do_not_share_a_limit(self):
        self.assertNotIn(429, self.attempts(lambda i: {"HTTP_CF_CONNECTING_IP": f"198.51.100.{i}"}))

    @override_settings(CLIENT_IP_HEADER="CF-Connecting-IP")
    def test_one_ipv6_network_counts_as_one_visitor(self):
        self.assertIn(429, self.attempts(lambda i: {"HTTP_CF_CONNECTING_IP": f"2001:db8:1:2::{i}"}))
        cache.clear()
        self.assertNotIn(429, self.attempts(lambda i: {"HTTP_CF_CONNECTING_IP": f"2001:db8:1:{i}::1"}))


@override_settings(CLIENT_IP_HEADER="CF-Connecting-IP")
class AccountLockoutTests(TestCase):
    """Guessing one account's password from many addresses, which a per-address limit can't see."""

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def login(self, i, email="mona@example.test", password="wrong"):
        body = {"email": email, "password": password}
        return client_for().post("/api/auth/login/", body, format="json", HTTP_CF_CONNECTING_IP=f"198.51.100.{i}")

    def test_the_account_pauses_and_a_password_reset_frees_it(self):
        user = make_user("mona@example.test")
        self.assertEqual({self.login(i).status_code for i in range(10)}, {400})
        self.assertEqual(self.login(11, password=PASSWORD).status_code, 429)  # even the right password waits
        make_user("omar@example.test")
        self.assertEqual(self.login(12, "omar@example.test", PASSWORD).status_code, 200)  # others are not affected
        body = {"uid": urlsafe_base64_encode(str(user.pk).encode()), "token": default_token_generator.make_token(user), "password": "A-brand-new-river-7"}
        self.assertEqual(client_for().post("/api/auth/password-reset/confirm/", body, format="json").status_code, 200)
        self.assertEqual(self.login(13, password="A-brand-new-river-7").status_code, 200)

    def test_an_unknown_address_pauses_the_same_way(self):
        codes = [self.login(i, "nobody@example.test").status_code for i in range(11)]
        self.assertEqual(codes, [400] * 10 + [429])


class PasswordStorageTests(TestCase):
    def test_new_passwords_use_argon2id_and_old_ones_upgrade_at_sign_in(self):
        user = make_user("a@example.test")
        self.assertTrue(user.password.startswith("argon2$argon2id$v=19$m=19456,t=2,p=1$"))
        User.objects.filter(pk=user.pk).update(password=make_password(PASSWORD, hasher="pbkdf2_sha256"))
        client = client_for()
        body = {"email": "a@example.test", "password": PASSWORD}
        self.assertEqual(client.post("/api/auth/login/", body, format="json").status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.password.startswith("argon2$argon2id$"))
        self.assertIsNotNone(client.get("/api/auth/session/").json()["user"])  # and they stay signed in


class InjectionTests(TestCase):
    def test_sql_in_any_filter_is_only_text(self):
        make_project(make_user("owner@example.test"))
        for attack in INJECTIONS:
            for name in ("search", "category", "tag", "sort", "status", "page"):
                response = self.client.get("/api/projects/", {name: attack})
                self.assertIn(response.status_code, (200, 404), (name, attack))
                self.assertNotIn("owner@example.test", response.content.decode())
                if name in ("search", "category", "tag"):
                    self.assertEqual(response.json()["count"], 0, (name, attack))
            self.assertIn(client_for().post("/api/auth/login/", {"email": attack, "password": attack}, format="json").status_code, (400,))
        self.assertEqual(User.objects.count(), 1)

    def test_a_nul_byte_is_refused_not_a_server_error(self):
        for url in ("/api/projects/?search=%00", "/api/tags/?q=a%00", "/discover?category=%00"):
            self.assertEqual(self.client.get(url).status_code, 400, url)


class UploadDecoderTests(TestCase):
    def test_a_disallowed_format_never_reaches_its_decoder(self):
        with patch("PIL.TiffImagePlugin.TiffImageFile.__init__", side_effect=AssertionError("decoded")):
            with self.assertRaises(ValidationError):
                clean_image(image_file("photo.jpg", fmt="TIFF"))


class LastLineOfDefenceTests(TestCase):
    """Even code that skips the API's checks can't store nonsense."""

    def test_the_database_refuses_impossible_rows(self):
        project = make_project(make_user("owner@example.test"))
        donor = make_user("donor@example.test")
        for write in (
            lambda: Donation.objects.create(project=project, donor=donor, amount=-50),
            lambda: Rating.objects.create(project=project, user=donor, rating=9),
            lambda: type(project).objects.filter(pk=project.pk).update(end_time=project.start_time),
        ):
            with self.assertRaises(IntegrityError), transaction.atomic():
                write()


class QueryBudgetTests(TestCase):
    """The number of queries must not grow with the number of campaigns."""

    def cost(self, url):
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(queries)

    def test_lists_cost_the_same_for_two_campaigns_or_ten(self):
        owner = make_user("owner@example.test")
        projects = [make_project(owner, raised="100") for _ in range(2)]
        urls = ["/api/projects/", "/api/home/", f"/api/projects/{projects[0].pk}/similar/", f"/api/projects/{projects[0].pk}/"]
        few = [self.cost(u) for u in urls]
        for _ in range(8):
            make_project(owner, raised="100")
        self.assertEqual([self.cost(u) for u in urls], few)

    @override_settings(HOME_CACHE_SECONDS=60)
    def test_the_home_page_is_remembered_until_something_changes(self):
        cache.clear()
        self.addCleanup(cache.clear)
        project = make_project(make_user("owner@example.test"), raised="100")
        full = self.cost("/api/home/")
        self.assertEqual(self.cost("/api/home/"), 3)
        self.assertGreater(full, 3)
        Donation.objects.create(project=project, donor=make_user("d@example.test"), amount=50)
        self.assertEqual(self.client.get("/api/home/").json()["stats"]["raised"], "150.00")
        project.is_hidden = True
        project.save()
        self.assertEqual(self.client.get("/api/home/").json()["newest"], [])


class EnumerationTests(TestCase):
    def register(self, email, phone="01012345678"):
        body = {"first_name": "Mona", "last_name": "Adel", "email": email, "password": PASSWORD, "phone_number": phone}
        return client_for().post("/api/auth/register/", body, format="json")

    def test_a_taken_phone_number_is_not_revealed(self):
        first, second = self.register("a@example.test"), self.register("b@example.test")
        self.assertEqual((first.status_code, first.json()), (second.status_code, second.json()))

    def test_a_slow_mail_server_does_not_reveal_who_has_an_account(self):
        make_user("known@example.test")

        def slow(*args, **kwargs):
            time.sleep(0.6)

        def seconds(email):
            start = time.perf_counter()
            client_for().post("/api/auth/password-reset/", {"email": email}, format="json")
            return time.perf_counter() - start

        with patch("users.api_views.send_mail", slow), override_settings(MAIL_IN_BACKGROUND=True):
            self.assertLess(abs(seconds("known@example.test") - seconds("unknown@example.test")), 0.3)


class DoubleDonationTests(TestCase):
    def test_a_double_click_donates_once(self):
        project = make_project(make_user("owner@example.test"))
        donor = client_for(make_user("donor@example.test"))
        send = lambda amount: donor.post(  # noqa: E731
            f"/api/projects/{project.id}/donate/", {"amount": amount}, format="json", HTTP_IDEMPOTENCY_KEY="one-click-1"
        )
        first, again = send("100"), send("100")
        self.assertEqual((first.status_code, again.status_code), (201, 200))
        self.assertEqual(Donation.objects.count(), 1)
        self.assertEqual(send("999").status_code, 409)  # the same key can't mean another amount


class PersonalDataAtRestTests(TestCase):
    def test_a_leaked_database_does_not_show_phone_numbers_or_birthdays(self):
        user = make_user("a@example.test", phone_number="01012345678", birthdate="2002-03-04")
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM users_user WHERE id = %s", [user.pk])
            row = " ".join(str(v) for v in cursor.fetchone())
        self.assertNotIn("01012345678", row)
        self.assertNotIn("2002-03-04", row)
        user = User.objects.get(pk=user.pk)
        self.assertEqual((user.phone_number, str(user.birthdate)), ("01012345678", "2002-03-04"))
