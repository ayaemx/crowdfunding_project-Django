from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings

from comments.models import Comment
from projects.models import Donation, Project, ProjectReport

from .helpers import category, client_for, make_project, make_user


class UpdatesAndBackersTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.test")
        self.donor = make_user("donor@example.test", first_name="Omar", last_name="Ali")
        self.project = make_project(self.owner)

    def test_only_the_owner_posts_updates_and_anyone_reads_them(self):
        url = f"/api/projects/{self.project.id}/updates/"
        body = {"title": "First wells dug", "body": "Two of three wells are finished. Photos next week."}
        self.assertEqual(client_for(self.donor).post(url, body, format="json").status_code, 403)
        self.assertEqual(client_for().post(url, body, format="json").status_code, 403)
        self.assertEqual(client_for(self.owner).post(url, body, format="json").status_code, 201)
        self.assertEqual(client_for(self.owner).post(url, {"title": "x", "body": "y"}, format="json").status_code, 400)
        listed = client_for().get(url).json()
        self.assertEqual([u["title"] for u in listed], ["First wells dug"])

    def test_backers_list_respects_anonymity(self):
        donate = f"/api/projects/{self.project.id}/donate/"
        client_for(self.donor).post(donate, {"amount": "100", "message": "Good luck!"}, format="json")
        shy = make_user("shy@example.test", first_name="Secret", last_name="Person")
        client_for(shy).post(donate, {"amount": "50", "is_anonymous": True}, format="json")
        backers = client_for().get(f"/api/projects/{self.project.id}/backers/").json()
        self.assertEqual([b["name"] for b in backers], ["Anonymous", "Omar Ali"])
        self.assertNotIn("Secret", str(backers))
        self.assertEqual(backers[1]["message"], "Good luck!")


class RatingAndReportTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.test")
        self.visitor = make_user("visitor@example.test")
        self.project = make_project(self.owner)

    def test_only_backers_can_rate_and_owners_cannot(self):
        url = f"/api/projects/{self.project.id}/rate/"
        self.assertEqual(client_for(self.visitor).post(url, {"rating": 5}, format="json").status_code, 400)
        self.assertEqual(client_for(self.owner).post(url, {"rating": 5}, format="json").status_code, 400)
        Donation.objects.create(project=self.project, donor=self.visitor, amount=Decimal("20"))
        self.assertEqual(client_for(self.visitor).post(url, {"rating": 9}, format="json").status_code, 400)
        response = client_for(self.visitor).post(url, {"rating": 4}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["rating"], 4.0)
        self.assertEqual(response.json()["viewer"]["my_rating"], 4)

    def test_reports_are_validated_and_one_per_person(self):
        url = f"/api/projects/{self.project.id}/report/"
        client = client_for(self.visitor)
        self.assertEqual(client.post(url, {"report_type": "nonsense", "description": "Looks like a scam to me"}, format="json").status_code, 400)
        self.assertEqual(client.post(url, {"report_type": "fraud", "description": "short"}, format="json").status_code, 400)
        self.assertEqual(client.post(url, {"report_type": "fraud", "description": "The photos are from a news site."}, format="json").status_code, 201)
        self.assertEqual(client.post(url, {"report_type": "fraud", "description": "Reporting again and again."}, format="json").status_code, 400)


class CancelTests(TestCase):
    def test_cancel_rules(self):
        owner = make_user("owner@example.test")
        mostly_funded = make_project(owner, target="1000", raised="300")
        fresh = make_project(owner, target="1000")
        client = client_for(owner)
        self.assertEqual(client.post(f"/api/projects/{mostly_funded.id}/cancel/", {}, format="json").status_code, 400)
        other = client_for(make_user("other@example.test"))
        self.assertEqual(other.post(f"/api/projects/{fresh.id}/cancel/", {}, format="json").status_code, 403)
        response = client.post(f"/api/projects/{fresh.id}/cancel/", {"reason": "Found another sponsor."}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "cancelled")


class ModerationTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.test")
        self.mod = make_user("mod@example.test", staff=True)
        self.project = make_project(self.owner)

    def test_featured_needs_a_request_and_a_moderator(self):
        owner = client_for(self.owner)
        self.assertEqual(owner.post(f"/api/moderation/featured/{self.project.id}/approve/", {}, format="json").status_code, 403)
        self.assertEqual(owner.post(f"/api/projects/{self.project.id}/request-featured/", {}, format="json").status_code, 200)
        self.assertEqual(owner.post(f"/api/projects/{self.project.id}/request-featured/", {}, format="json").status_code, 400)
        mod = client_for(self.mod)
        queue = mod.get("/api/moderation/featured/").json()
        self.assertEqual([p["id"] for p in queue], [self.project.id])
        self.assertEqual(mod.post(f"/api/moderation/featured/{self.project.id}/approve/", {}, format="json").status_code, 200)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_featured)
        self.assertEqual(self.project.featured_status, Project.FEATURED_APPROVED)

    def test_reports_can_be_dismissed_or_lead_to_hiding(self):
        for i in range(2):
            reporter = make_user(f"r{i}@example.test")
            ProjectReport.objects.create(project=self.project, reporter=reporter, report_type="fraud", description="Stolen photos.")
        mod = client_for(self.mod)
        reports = mod.get("/api/moderation/reports/").json()
        self.assertEqual(len(reports[0]["reports"]), 2)
        self.assertEqual(mod.post(f"/api/moderation/reports/{self.project.id}/hide/", {}, format="json").status_code, 400)
        response = mod.post(f"/api/moderation/reports/{self.project.id}/hide/", {"reason": "Photos copied from a news article."}, format="json")
        self.assertEqual(response.status_code, 200)
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_hidden)
        self.assertFalse(ProjectReport.objects.filter(status="open").exists())
        self.assertEqual(ProjectReport.objects.first().reviewed_by, self.mod)
        self.assertEqual(client_for().get(f"/api/projects/{self.project.id}/").status_code, 404)
        mod.post(f"/api/moderation/projects/{self.project.id}/unhide/", {}, format="json")
        self.assertEqual(client_for().get(f"/api/projects/{self.project.id}/").status_code, 200)

    def test_non_staff_cannot_reach_any_moderation_endpoint(self):
        client = client_for(self.owner)
        for url in ["/api/moderation/summary/", "/api/moderation/reports/", "/api/moderation/comments/", "/api/moderation/hidden/"]:
            self.assertEqual(client.get(url).status_code, 403, url)


class CommentTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.test")
        self.alice = make_user("alice@example.test")
        self.project = make_project(self.owner)
        self.url = f"/api/comments/project/{self.project.id}/"

    def test_comments_replies_and_deletion_rules(self):
        alice = client_for(self.alice)
        self.assertEqual(client_for().post(self.url, {"content": "Hi"}, format="json").status_code, 403)
        self.assertEqual(alice.post(self.url, {"content": " "}, format="json").status_code, 400)
        top = alice.post(self.url, {"content": "Where will the wells be?"}, format="json").json()
        reply = client_for(self.owner).post(self.url, {"content": "In Minya.", "parent": top["id"]}, format="json")
        self.assertEqual(reply.status_code, 201)
        nested = alice.post(self.url, {"content": "Thanks!", "parent": reply.json()["id"]}, format="json")
        self.assertEqual(nested.status_code, 400)
        listed = client_for().get(self.url).json()
        self.assertEqual(listed[0]["replies"][0]["content"], "In Minya.")
        bob = client_for(make_user("bob@example.test"))
        self.assertEqual(bob.delete(f"/api/comments/{top['id']}/").status_code, 403)
        self.assertEqual(alice.delete(f"/api/comments/{top['id']}/").status_code, 204)

    def test_heavily_reported_comments_disappear_until_reviewed(self):
        comment = Comment.objects.create(project=self.project, user=self.alice, content="Buy cheap watches here")
        for i in range(3):
            reporter = client_for(make_user(f"r{i}@example.test"))
            reporter.post(f"/api/comments/{comment.id}/report/", {"report_type": "spam", "description": "Spam link"}, format="json")
        self.assertEqual(client_for().get(self.url).json(), [])
        mod = client_for(make_user("mod@example.test", staff=True))
        self.assertEqual(mod.get("/api/moderation/comments/").json()[0]["pending_reports"], 3)

    def test_reporter_keeps_a_note_when_a_comment_is_hidden(self):
        comment = Comment.objects.create(project=self.project, user=self.alice, content="Click my link", report_count=2)
        bob = client_for(make_user("bob@example.test"))
        bob.post(f"/api/comments/{comment.id}/report/", {"report_type": "spam", "description": "Spam link"}, format="json")
        self.assertEqual(client_for().get(self.url).json(), [])
        mine = bob.get(self.url).json()[0]
        self.assertEqual((mine["my_report"], mine["content"]), ("pending", ""))
        client_for(make_user("mod@example.test", staff=True)).post(f"/api/moderation/comments/{comment.id}/hide/")
        mine = bob.get(self.url).json()[0]
        self.assertEqual((mine["my_report"], mine["content"]), ("approved", ""))

    def test_only_the_reporter_sees_a_comment_as_reported(self):
        comment = Comment.objects.create(project=self.project, user=self.alice, content="Click my link")
        bob = client_for(make_user("bob@example.test"))
        self.assertIsNone(bob.get(self.url).json()[0]["my_report"])
        bob.post(f"/api/comments/{comment.id}/report/", {"report_type": "spam", "description": "Spam link"}, format="json")
        self.assertEqual(bob.get(self.url).json()[0]["my_report"], "pending")
        for other in (client_for(), client_for(self.alice)):
            self.assertIsNone(other.get(self.url).json()[0]["my_report"])
        client_for(make_user("mod@example.test", staff=True)).post(f"/api/moderation/comments/{comment.id}/dismiss/")
        self.assertEqual(bob.get(self.url).json()[0]["my_report"], "dismissed")


class HomeTests(TestCase):
    def test_home_numbers_are_real(self):
        owner = make_user("owner@example.test")
        make_project(owner, target="1000", raised="250")
        make_project(owner, target="1000", raised="1000", is_featured=True)
        hidden = make_project(owner, target="1000", raised="500")
        hidden.is_hidden = True
        hidden.save()
        stats = client_for().get("/api/home/").json()["stats"]
        self.assertEqual(stats, {"raised": "1250.00", "backers": 2, "campaigns": 2, "funded": 1})

    def test_listing_filters_and_sorting(self):
        owner = make_user("owner@example.test")
        water = category("Water")
        a = make_project(owner, title="Wells for Minya", category=water)
        make_project(owner, title="Books for Aswan")
        make_project(owner, title="Future plans", starts_in_days=5)
        client = client_for()
        self.assertEqual([p["id"] for p in client.get("/api/projects/?category=water").json()["results"]], [a.id])
        self.assertEqual(client.get("/api/projects/?search=aswan").json()["count"], 1)
        self.assertEqual(client.get("/api/projects/").json()["count"], 2)  # upcoming excluded by default
        self.assertEqual(client.get("/api/projects/?status=all").json()["count"], 3)


class AssistantTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.test")
        self.project = make_project(self.owner, title="Clean water wells for Minya", category=category("Water"))
        make_project(self.owner, title="Books for a school library")

    def test_finder_works_without_ai_credentials(self):
        response = client_for().post("/api/assistant/find/", {"message": "I want to help with clean water"}, format="json")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["source"], "rules")
        self.assertEqual([p["id"] for p in body["projects"]], [self.project.id])

    @override_settings(AI_ACCOUNT_ID="acct", AI_API_TOKEN="token")
    def test_finder_only_returns_real_campaigns_even_if_the_model_misbehaves(self):
        replies = iter(
            [
                {"intent": "search", "keywords": ["water"], "categories": ["water", "made-up"], "reply": "Sure!"},
                {
                    "intro": "Here you go <script>alert(1)</script>",
                    "picks": [{"id": 999999, "reason": "invented"}, {"id": self.project.id, "reason": "Clean water for families."}],
                },
            ]
        )
        with mock.patch("assistant.views.ask_json", side_effect=lambda *a, **k: next(replies)):
            body = client_for().post("/api/assistant/find/", {"message": "water please"}, format="json").json()
        self.assertEqual([p["id"] for p in body["projects"]], [self.project.id])
        self.assertEqual(body["projects"][0]["reason"], "Clean water for families.")
        self.assertEqual(body["source"], "ai")

    def test_coach_requires_sign_in_and_falls_back_to_rules(self):
        payload = {"title": "Help", "story": "We need money for our school. Please donate."}
        self.assertEqual(client_for().post("/api/assistant/coach/", payload, format="json").status_code, 403)
        body = client_for(self.owner).post("/api/assistant/coach/", payload, format="json").json()
        self.assertEqual(body["source"], "rules")
        self.assertTrue(any("spent" in m for m in body["missing"]))

    @override_settings(AI_ACCOUNT_ID="acct", AI_API_TOKEN="token")
    def test_coach_output_is_cleaned_and_capped(self):
        fake = {
            "title_ideas": ["A" * 200, "Clear title", "", 42],
            "summary": "One line.\u0007",
            "missing": ["Budget"] * 10,
            "improved_story": "Story " * 2000,
        }
        with mock.patch("assistant.views.ask_json", return_value=fake):
            body = client_for(self.owner).post(
                "/api/assistant/coach/", {"title": "Wells for Minya", "story": "We will dig wells for families. " * 3}, format="json"
            ).json()
        self.assertEqual(len(body["title_ideas"]), 2)
        self.assertTrue(all(len(t) <= 70 for t in body["title_ideas"]))
        self.assertEqual(body["summary"], "One line.")
        self.assertEqual(len(body["missing"]), 5)
        self.assertLessEqual(len(body["improved_story"]), 4000)
