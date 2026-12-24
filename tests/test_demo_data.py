import os
import tempfile
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.test import TestCase, override_settings

from projects.models import Donation, Project, ProjectPicture

from .helpers import client_for, make_project, make_user


def run(value):
    with patch.dict(os.environ, {"DEMO_DATA": value}):
        call_command("demo_data", stdout=StringIO())


class DemoDataTests(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        media = override_settings(MEDIA_ROOT=folder.name)
        media.enable()
        self.addCleanup(media.disable)

    def test_does_nothing_unless_asked(self):
        run("")
        self.assertFalse(Project.objects.exists())

    def test_adds_once_and_restores_lost_images(self):
        run("1")
        counts = Project.objects.count(), Donation.objects.count()
        name = ProjectPicture.objects.first().image.name
        default_storage.delete(name)
        run("1")
        self.assertEqual((Project.objects.count(), Donation.objects.count()), counts)
        self.assertTrue(default_storage.exists(name))
        self.assertFalse(any(u.has_usable_password() for u in get_user_model().objects.all()))

    def test_fills_home_and_moderation(self):
        run("1")
        home = client_for().get("/api/home/").json()
        self.assertTrue(home["has_demo_data"])
        for row in ("featured", "ending_soon", "newest", "nearly_funded"):
            self.assertTrue(home[row], row)
        self.assertGreater(home["stats"]["funded"], 0)
        queue = client_for(make_user("mod@example.test", staff=True)).get("/api/moderation/summary/").json()
        self.assertTrue(all(queue.values()), queue)

    def test_removal_keeps_real_campaigns(self):
        real = make_project(make_user("real@example.test"))
        run("1")
        run("0")
        self.assertEqual(list(Project.objects.all()), [real])
        self.assertEqual(real.pictures.count(), 1)
        self.assertFalse(client_for().get("/api/home/").json()["has_demo_data"])

    def test_restored_campaign_can_ask_to_be_featured_again(self):
        owner = make_user("owner@example.test")
        project = make_project(owner, is_featured=True, featured_status=Project.FEATURED_APPROVED)
        mod = client_for(make_user("mod@example.test", staff=True))
        self.assertEqual(mod.post(f"/api/moderation/projects/{project.pk}/hide/", {"reason": "Check"}).status_code, 200)
        self.assertEqual(mod.post(f"/api/moderation/projects/{project.pk}/unhide/").status_code, 200)
        self.assertEqual(client_for(owner).post(f"/api/projects/{project.pk}/request-featured/").status_code, 200)

    def test_cancelling_leaves_the_featured_queue(self):
        owner = make_user("owner@example.test")
        project = make_project(owner, featured_status=Project.FEATURED_REQUESTED)
        self.assertEqual(client_for(owner).post(f"/api/projects/{project.pk}/cancel/").status_code, 200)
        queue = client_for(make_user("mod@example.test", staff=True)).get("/api/moderation/featured/").json()
        self.assertEqual(queue, [])
