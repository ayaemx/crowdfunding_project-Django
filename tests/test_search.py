from django.test import TestCase

from tags.models import Tag

from .helpers import category, client_for, make_project, make_user


class SearchTests(TestCase):
    def setUp(self):
        owner = make_user("owner@example.test")
        story = "We asked our neighbours and families what would help most. Reports are posted at every step. " * 2

        def add(name, cause, tags=(), **extra):
            project = make_project(owner, title=name, category=category(cause), details=story, **extra)
            project.tags.set([Tag.objects.get_or_create(name=t)[0] for t in tags])
            return project.title

        self.clinic = add("A mobile clinic around Minya", "Health", ["clinic"], raised="6000")
        self.glasses = add("Glasses for 200 schoolchildren", "Health", ["school"], raised="9000")
        self.school = add("Rebuild four classrooms in Sohag", "Education", ["school", "children"])
        self.well = add("A deep well near Fayoum", "Water", ["village"])
        self.bakery = add("Reopen the village bakery", "Small Business", ["bakery", "village"])
        category("Shelter")

    def find(self, message="", **extra):
        body = client_for().post("/api/assistant/find/", {"message": message, **extra}, format="json").json()
        self.reply = body["reply"]
        return [p["title"] for p in body["projects"]]

    def test_everyday_words_lead_to_the_cause(self):
        for words in ("medical", "Medical care", "doctor", "helth", "hospitals", "علاج", "العلاج", "health"):
            self.assertEqual(set(self.find(words)), {self.clinic, self.glasses}, words)
            self.assertIn("Health", self.reply)

    def test_other_causes(self):
        self.assertEqual(self.find("clean water for villages"), [self.well])
        self.assertEqual(self.find("help a small farmer"), [self.bakery])
        self.assertEqual(set(self.find("childern education")), {self.school})

    def test_places_and_related_tags(self):
        self.assertEqual(self.find("Minya"), [self.clinic])
        self.assertEqual(self.find("school"), [self.school, self.glasses])

    def test_words_every_story_uses_find_nothing(self):
        self.assertEqual(self.find("neighbours"), [])
        self.assertEqual(self.find("spaceship"), [])
        self.assertEqual(self.find("homeless"), [])

    def test_choosing_a_cause_and_an_order(self):
        self.assertEqual(self.find(category="health", order="nearly_funded"), [self.glasses, self.clinic])
        self.assertEqual(self.find("medical care that's nearly funded"), [self.glasses, self.clinic])
        self.assertEqual(self.find(category="shelter"), [])
        self.assertIn("Shelter", self.reply)
        self.assertEqual(client_for().post("/api/assistant/find/", {}, format="json").status_code, 400)
