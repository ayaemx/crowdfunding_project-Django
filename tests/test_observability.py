import json
import logging
import re
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings

from crowdfunding_projectt.observability import JsonFormatter

from .helpers import client_for, make_user


class SecurityEventTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def events(self, act):
        with self.assertLogs("ezwa.security", "INFO") as logs:
            act()
        return [json.loads(JsonFormatter().format(r)) for r in logs.records]

    def login(self, email, password, **headers):
        return client_for().post("/api/auth/login/", {"email": email, "password": password}, format="json", **headers)

    @override_settings(CLIENT_IP_HEADER="CF-Connecting-IP")
    def test_a_failed_sign_in_is_recorded_without_the_email_or_password(self):
        make_user("mona@example.test")
        event = self.events(lambda: self.login("mona@example.test", "hunter2-guess", HTTP_CF_CONNECTING_IP="198.51.100.7"))[0]
        self.assertEqual((event["event"], event["ip"], event["app"]), ("login_failed", "198.51.100.7", "ezwa"))
        self.assertNotIn("mona@example.test", json.dumps(event))
        self.assertNotIn("hunter2-guess", json.dumps(event))
        self.assertEqual(len(event["account"]), 16)

    def test_scanners_and_refused_requests_are_recorded(self):
        self.assertEqual(self.events(lambda: self.client.get("/.env"))[0]["event"], "probe")
        nosy = client_for(make_user())
        self.assertEqual(self.events(lambda: nosy.get("/api/moderation/summary/"))[0]["event"], "forbidden")

    def test_links_with_tokens_never_reach_the_log(self):
        with self.assertLogs("ezwa.access", "INFO") as logs:
            self.client.get("/activate?uid=MQ&token=secret-token-1")
        self.assertNotIn("secret-token-1", " ".join(JsonFormatter().format(r) for r in logs.records))

    def test_user_input_cannot_forge_a_log_line(self):
        record = logging.makeLogRecord({"msg": 'x\n{"event":"login_ok"}', "name": "ezwa.security"})
        self.assertEqual(len(JsonFormatter().format(record).splitlines()), 1)

    def test_every_response_carries_its_own_request_id(self):
        first = self.client.get("/healthz", headers={"X-Request-ID": "forged"}).headers["X-Request-ID"]
        self.assertNotEqual(first, "forged")
        self.assertNotEqual(first, self.client.get("/healthz").headers["X-Request-ID"])

    def test_the_wazuh_rules_know_every_event_the_code_sends(self):
        sent = set()
        for folder in ("users", "crowdfunding_projectt"):
            for file in (Path(settings.BASE_DIR) / folder).glob("*.py"):
                sent |= set(re.findall(r'security_event\("(\w+)"', file.read_text()))
        rules = (Path(settings.BASE_DIR) / "ops/wazuh/ezwa_rules.xml").read_text()
        self.assertEqual(sent, set(re.findall(r"\^(\w+)\$(?=[|<])", rules)) - {"ezwa"})

    def test_ready_checks_the_database(self):
        self.assertEqual(self.client.get("/readyz").json(), {"ok": True})
