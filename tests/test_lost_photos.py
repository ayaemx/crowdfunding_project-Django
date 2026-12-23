from django.core.files.storage import default_storage
from django.test import TestCase

from projects.models import ProjectPicture

from .helpers import client_for, image_file, make_project, make_user


class LostPhotoTests(TestCase):
    """The local disk is wiped on each deploy; the database still remembers the photos."""

    def setUp(self):
        self.owner = make_user("owner@example.test")
        self.project = make_project(self.owner)
        self.url = f"/api/projects/{self.project.id}/"
        self.main = self.project.pictures.get()

    def lose(self, picture):
        default_storage.delete(picture.image.name)

    def test_a_lost_photo_has_no_address(self):
        self.assertIn(self.main.image.name, client_for().get(self.url).json()["image"])
        self.lose(self.main)
        body = client_for().get(self.url).json()
        self.assertIsNone(body["image"])
        self.assertEqual(body["pictures"], [])

    def test_another_photo_steps_in_for_a_lost_main_one(self):
        second = ProjectPicture.objects.create(image=image_file("b.jpg"))
        self.project.pictures.add(second)
        self.lose(self.main)
        body = client_for().get(self.url).json()
        self.assertIn(second.image.name, body["image"])
        self.assertEqual([p["id"] for p in body["pictures"]], [second.id])

    def test_owner_can_still_edit_and_new_photos_replace_lost_ones(self):
        self.lose(self.main)
        owner = client_for(self.owner)
        self.assertEqual(owner.patch(self.url, {"title": "Children's education"}, format="json").status_code, 200)
        response = owner.patch(self.url, {"images": [image_file("new.jpg")]}, format="multipart")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.project.pictures.count(), 1)
        self.assertIsNotNone(response.json()["image"])

    def test_the_last_real_photo_cannot_be_removed(self):
        response = client_for(self.owner).patch(self.url, {"remove_images": [self.main.id]}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_the_only_photo_can_be_swapped_for_a_new_one(self):
        data = {"remove_images": [self.main.id], "images": [image_file("new.jpg")]}
        response = client_for(self.owner).patch(self.url, data, format="multipart")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(self.project.pictures.get().is_main)
