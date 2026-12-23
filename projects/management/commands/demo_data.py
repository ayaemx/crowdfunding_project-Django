"""Fill the site with fictional campaigns so every feature has something to show.

DEMO_DATA=1 adds them, DEMO_DATA=0 removes them, unset does nothing. Safe on every start:
an existing set is left alone, except that illustrations missing from the disk are put back
(free hosting wipes the disk on each restart).
"""

import os
import random
from datetime import timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from categories.models import Category
from comments.models import Comment, CommentReport
from projects.models import Donation, Project, ProjectPicture, ProjectReport, ProjectUpdate, Rating
from tags.models import Tag

DOMAIN = "demo.ezwa.example"  # .example is reserved: these addresses can never receive mail
IMAGES = Path(__file__).resolve().parents[2] / "demo_images"
STORED = "project_pictures/demo-{}.jpg"
NOTE = "This is a fictional campaign, created to demonstrate Ezwa. No money is collected."

CREATORS = ["Mariam Adel", "Youssef Kamal", "Nadia Farouk", "Karim Sabry"]
BACKERS = [
    "Salma Hany", "Omar Fathy", "Hana Mostafa", "Tarek Naguib", "Laila Samir", "Ahmed Refaat", "Dina Wael",
    "Mahmoud Essam", "Rana Sherif", "Khaled Zaki", "Farida Amin", "Hassan Gamal", "Yara Lotfy", "Amr Shawky",
    "Nour Ashraf", "Sherif Halim", "Mona Rashad", "Ziad Hamdy", "Reem Magdy", "Adel Fouad", "Jana Tamer",
    "Bassem Nabil", "Heba Ragab", "Seif Mansour",
]  # fmt: skip

# key, image, category, title, summary, goal, funded %, backers, started days ago, ends in days, tags, extra fields
CAMPAIGNS = [
    ("school", "school", "Education", "Rebuild four classrooms in Sohag",
     "New roofs, desks and windows for 160 pupils.", 180000, 78, 21, 24, 26, ["school", "children"], {"is_featured": True}),
    ("laptops", "laptops", "Education", "A coding club for teenagers in Aswan",
     "Fifteen refurbished laptops and a year of weekend lessons.", 120000, 45, 14, 12, 40, ["coding", "youth"], {}),
    ("clinic", "clinic", "Health", "A mobile clinic for villages around Minya",
     "Monthly check-ups for families far from a hospital.", 350000, 62, 23, 30, 33, ["clinic", "families"], {"is_featured": True}),
    ("glasses", "glasses", "Health", "Glasses for 200 schoolchildren",
     "Eye tests and free glasses, so nobody squints at the board.", 60000, 96, 19, 22, 5, ["children", "school"], {}),
    ("well", "well", "Water", "A deep well for a village near Fayoum",
     "Clean water within a five-minute walk for 90 homes.", 140000, 88, 20, 28, 8, ["water", "village"], {"is_featured": True}),
    ("filter", "filter", "Water", "Water filters for 75 homes in Qena",
     "Filters, spare parts and a trained local technician.", 75000, 31, 9, 8, 45, ["water", "families"], {}),
    ("food", "food", "Food & Relief", "Monthly food boxes for 100 families",
     "Rice, oil, lentils and fresh vegetables for six months.", 90000, 112, 24, 26, 12, ["food", "families"], {}),
    ("meals", "meals", "Food & Relief", "Hot koshary for night-shift workers",
     "A community kitchen serving 80 warm meals a night.", 48000, 54, 13, 15, 9, ["food", "volunteers"], {}),
    ("roof", "roof", "Shelter", "Rainproof roofs before the winter storms",
     "Repairs for twelve homes in rural Beheira.", 110000, 18, 6, 6, 38, ["housing", "winter"], {}),
    ("sewing", "sewing", "Small Business", "A sewing workshop run by ten mothers",
     "Machines and fabric to turn a skill into an income.", 85000, 69, 17, 20, 21, ["women", "crafts"], {}),
    ("bakery", "bakery", "Small Business", "Help Am Hassan reopen the village bakery",
     "A new oven for the only bakery in the village.", 65000, 15, 5, 4, 52, ["bakery", "village"],
     {"featured_status": Project.FEATURED_REQUESTED}),
    ("library", "library", "Community", "A free library in an old Alexandria shop",
     "Two thousand books, reading hours and homework help.", 70000, 40, 12, 14, 30, ["books", "children"],
     {"featured_status": Project.FEATURED_REQUESTED}),
    ("park", "park", "Community", "A small park for Shubra's children",
     "Trees, swings and shade on an empty plot.", 95000, 0, 0, -6, 50, ["children", "green"], {}),
    ("blankets", "roof", "Shelter", "500 warm blankets for last month's cold",
     "Delivered door to door by volunteers.", 50000, 104, 22, 60, -10, ["winter", "volunteers"], {}),
    # For the moderation queue
    ("returns", "bakery", "Small Business", "Double your donation in 30 days",
     "Back our shop now and get twice your money back.", 40000, 4, 2, 5, 35, ["shop"], {}),
    ("copied", "library", "Community", "Books for schools (copied from another page)",
     "Text and pictures taken from a different campaign.", 30000, 6, 2, 7, 28, ["books"], {}),
    ("phones", "laptops", "Community", "Free phones for the first 50 backers",
     "Give 100 EGP and enter the draw.", 20000, 0, 0, 9, 25, ["giveaway"],
     {"is_hidden": True, "hidden_reason": "Prize draws aren't allowed. Edit the campaign and contact us to restore it."}),
]  # fmt: skip

STORY = """{summary}

Why it matters
The people behind this campaign asked their neighbours what would help most, and this is what came up again and again. A small group has already done the groundwork: they visited, took measurements and collected price quotes from local suppliers.

How the money is used
About 70% pays for materials and equipment, 20% for local labour and transport, and 10% is kept for maintenance in the first year. If the campaign passes its goal, the extra goes to the next family or street on the list.

What happens next
Updates are posted here at every step, with what was bought and what is still missing.

{note}"""

MESSAGES = ["Good luck, we're with you!", "ربنا يبارك في مجهودكم", "Small amount, big love.", "For my grandmother.",
            "Proud of this team.", "كلنا عزوتكم", "", "", "", ""]  # fmt: skip
COMMENTS = [
    ("Who is supervising the work on site?", "A local engineer volunteers with us and visits every week."),
    ("Can I help in person as well?", "Yes please! We go out most Fridays."),
    ("ما شاء الله، فكرة جميلة جدًا", None),
]


def store_image(name):
    path = STORED.format(name)
    if not default_storage.exists(path):
        default_storage.save(path, ContentFile((IMAGES / f"{name}.jpg").read_bytes()))
    return path


def split(total, parts, rng):
    """Split a sum into `parts` believable donations (multiples of 10, at least 10 each)."""
    weights = [rng.uniform(0.3, 2) for _ in range(parts)]
    amounts = [max(10, int(total * w / sum(weights)) // 10 * 10) for w in weights]
    amounts[0] = max(10, amounts[0] + total - sum(amounts))
    return amounts


class Command(BaseCommand):
    help = "Add (DEMO_DATA=1) or remove (DEMO_DATA=0) fictional campaigns."

    def handle(self, *args, **options):
        mode = os.environ.get("DEMO_DATA", "").strip()
        users = get_user_model().objects.filter(email__endswith=f"@{DOMAIN}")
        if mode == "1":
            for name in sorted({c[1] for c in CAMPAIGNS}):
                store_image(name)
            if not users.exists():
                self.create()
                self.stdout.write(f"Added {len(CAMPAIGNS)} demo campaigns.")
        elif mode == "0" and users.exists():
            self.remove(users)
            self.stdout.write("Removed the demo campaigns.")

    @transaction.atomic
    def remove(self, users):
        # Deleting the demo people also deletes their campaigns, donations, comments and reports.
        ProjectPicture.objects.filter(image__startswith=STORED.split("{")[0]).delete()
        users.delete()
        for name in {c[1] for c in CAMPAIGNS}:
            transaction.on_commit(lambda path=STORED.format(name): default_storage.delete(path))

    def person(self, name):
        first, last = name.split()
        # No password is set, so nobody can sign in as these people.
        return get_user_model().objects.create_user(
            email=f"{first}.{last}@{DOMAIN}".lower(), first_name=first, last_name=last
        )

    @transaction.atomic
    def create(self):
        rng = random.Random(7)
        now = timezone.now()
        creators = [self.person(n) for n in CREATORS]
        backers = [self.person(n) for n in BACKERS]
        made = {}
        for i, row in enumerate(CAMPAIGNS):
            key, image, category, title, summary, goal, percent, count, ago, left, tags, extra = row
            if extra.get("is_featured"):
                extra = {**extra, "featured_status": Project.FEATURED_APPROVED}
            started = now - timedelta(days=ago, hours=i)
            project = Project.objects.create(
                owner=creators[i % len(creators)], title=title, summary=summary, total_target=goal,
                details=STORY.format(summary=summary, note=NOTE),
                category=Category.objects.get_or_create(name=category)[0],
                start_time=started, end_time=now + timedelta(days=left, hours=12), **extra,
            )  # fmt: skip
            made[key] = project
            Project.objects.filter(pk=project.pk).update(created_at=min(started, now - timedelta(hours=i + 1)))
            project.pictures.add(ProjectPicture.objects.create(image=STORED.format(image), is_main=True))
            project.tags.set([Tag.objects.get_or_create(name=t)[0] for t in ["demo", *tags]])
            if count:
                self.support(project, rng.sample(backers, count), goal * percent // 100, started, now, rng)

        self.moderation_queue(made, backers)

    def support(self, project, people, total, started, now, rng):
        last = min(now, project.end_time)
        donations = Donation.objects.bulk_create(
            Donation(donor=who, project=project, amount=amount, message=rng.choice(MESSAGES), is_anonymous=rng.random() < 0.15)
            for who, amount in zip(people, split(total, len(people), rng))
        )
        for donation in donations:  # auto_now_add ignores a date given at creation
            donation.donation_date = started + (last - started) * rng.uniform(0.02, 0.98)
        Donation.objects.bulk_update(donations, ["donation_date"])
        if len(people) < 5:
            return
        Rating.objects.bulk_create(
            Rating(user=who, project=project, rating=rng.choice([4, 5, 5, 5, 3])) for who in people[: len(people) // 2]
        )
        ProjectUpdate.objects.create(
            project=project, title="We've started, thank you!",
            body="The first quotes are in and we've booked the supplier. Photos and receipts will follow in the next update.",
        )  # fmt: skip
        for (question, answer), who in zip(COMMENTS[: 2 + project.pk % 2], people):
            comment = Comment.objects.create(project=project, user=who, content=question)
            if answer:
                Comment.objects.create(project=project, user=project.owner, content=answer, parent=comment)

    def moderation_queue(self, made, backers):
        def report(project, who, kind, text):
            ProjectReport.objects.create(project=project, reporter=who, report_type=kind, description=text)

        report(made["returns"], backers[0], "fraud", "Promises to pay donors back double. This looks like a scam.")
        report(made["returns"], backers[1], "fraud", "No crowdfunding campaign can guarantee a return like this.")
        report(made["returns"], backers[2], "spam", "The same text was posted in several places.")
        report(made["copied"], backers[3], "copyright", "The story and photos were copied from another campaign.")
        report(made["library"], backers[4], "other", "I think the address is wrong. Please check it with the creator.")

        for key, author, text, reasons in [
            ("school", backers[5], "Buy cheap followers here, message me!!!", ["spam", "spam"]),
            ("well", backers[6], "This will never work, you are all wasting your time.", ["harassment"]),
        ]:
            comment = Comment.objects.create(
                project=made[key], user=author, content=text, is_reported=True, report_count=len(reasons)
            )
            for who, kind in zip(backers[10:], reasons):
                CommentReport.objects.create(
                    comment=comment, reporter=who, report_type=kind,
                    description="Advertising, not about the campaign." if kind == "spam" else "Rude to the creator.",
                )  # fmt: skip
