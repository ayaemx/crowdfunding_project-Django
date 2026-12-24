"""What search engines and link previews see.

The site is a React app, so the raw HTML used to be the same for every address: one title,
one description, and "200 OK" even for pages that don't exist. Google can run JavaScript
(slowly); LinkedIn, WhatsApp and most other crawlers don't run it at all. So the server
fills in the head for the exact page asked for, answers 404 when there is no such page,
and adds a plain-text version of the content for readers without JavaScript.
"""

import json
import re
from dataclasses import dataclass, field
from urllib.parse import quote
from xml.etree import ElementTree as ET

from django.conf import settings
from django.db.models import Q
from django.templatetags.static import static
from django.utils import timezone
from django.utils.html import escape
from django.utils.text import Truncator

from categories.models import Category
from projects.api_views import base_queryset
from projects.management.commands.demo_data import DOMAIN as DEMO_DOMAIN
from projects.models import Project
from projects.serializers import on_hand

HOME_TITLE = f"{settings.SITE_NAME} | Crowdfunding for causes across Egypt"
HOME_DESCRIPTION = (
    f"{settings.SITE_NAME} (عزوة) is a crowdfunding platform for community causes in Egypt. "
    "Back a campaign, start your own, or let our assistant help you find a cause."
)
CAMPAIGN = re.compile(r"^/campaigns/(\d{1,18})(?:-[^/]*)?$")
# Real pages that only make sense for the person using them: they work, and stay out of search.
PRIVATE = re.compile(
    r"^/(start|dashboard|settings|moderation|login|register|check-email|activate|forgot-password|reset-password"
    r"|campaigns/\d+[^/]*/edit)$"
)


@dataclass
class Page:
    title: str = HOME_TITLE
    description: str = HOME_DESCRIPTION
    path: str = "/"  # the one address this content should be known by
    image: str = ""
    index: bool = True
    status: int = 200
    redirect: str = ""
    data: list = field(default_factory=list)  # schema.org objects
    preload: str = ""  # the page's main picture, so it loads alongside the script and not after it
    text: str = ""  # HTML for readers without JavaScript; every value in it is escaped


def absolute(path: str) -> str:
    return path if path.startswith("http") else f"{settings.SITE_URL}{path}"


def campaign_path(project) -> str:
    return f"/campaigns/{project.pk}" + (f"-{project.slug}" if project.slug else "")


def is_demo(project) -> bool:
    return project.owner.email.endswith(f"@{DEMO_DOMAIN}")


def listing(projects) -> str:
    rows = "".join(
        f'<li><a href="{escape(quote(campaign_path(p)))}">{escape(p.title)}</a> {escape(p.summary)}</li>' for p in projects
    )
    return f"<ul>{rows}</ul>" if rows else ""


def breadcrumbs(*steps):
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": n, "name": name, "item": absolute(quote(path, safe="/?=&-"))}
            for n, (name, path) in enumerate(steps, 1)
        ],
    }


def home_page():
    site = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": settings.SITE_NAME,
        "alternateName": "عزوة",
        "url": absolute("/"),
    }
    newest = Project.objects.running().order_by("-created_at")[:12]
    text = f"<h1>Crowdfunding for causes across Egypt</h1><p>{escape(HOME_DESCRIPTION)}</p>{listing(newest)}"
    hero = next((settings.FRONTEND_DIST / "assets").glob("ezwa-group-talk-*.webp"), None)
    return Page(data=[site], text=text, preload=f"{settings.STATIC_URL}assets/{hero.name}" if hero else "")


def discover_page(params):
    category = Category.objects.filter(slug=params.get("category", ""), is_active=True).first()
    projects = Project.objects.running().order_by("-created_at")
    if category:
        path, heading = f"/discover?category={category.slug}", f"{category.name} campaigns in Egypt"
        projects = projects.filter(category=category)
        description = f"Running {category.name.lower()} campaigns on {settings.SITE_NAME}: see who each one helps, how much is left to raise, and back one."
        data = [breadcrumbs(("Home", "/"), ("Discover", "/discover"), (category.name, path))]
    else:
        path, heading = "/discover", "Discover campaigns in Egypt"
        description = f"Every running campaign on {settings.SITE_NAME}, by cause: education, health, clean water, shelter and more. Find one that matters to you."
        data = [breadcrumbs(("Home", "/"), ("Discover", "/discover"))]
    return Page(
        title=f"{heading} | {settings.SITE_NAME}",
        description=description,
        path=path,  # sorted, searched and paged versions all point here, so they don't compete
        index=not (params.get("search") or params.get("tag")),
        data=data,
        text=f"<h1>{escape(heading)}</h1><p>{escape(description)}</p>{listing(projects[:24])}",
    )


def campaign_page(pk, path, user):
    project = base_queryset().public().filter(pk=pk).first()
    if project is None:
        # Its owner and moderators can still open a hidden campaign; to everyone else it's gone.
        if user.is_authenticated and Project.objects.filter(pk=pk).filter(Q() if user.is_staff else Q(owner=user)).exists():
            return Page(path=path, index=False)
        return not_found(path)
    canonical = campaign_path(project)
    if path != canonical:
        return Page(redirect=canonical)
    description = Truncator(" ".join((project.summary or project.details).split())).chars(155)
    photos = [p.image for p in project.pictures.all() if on_hand(p.image)]
    steps = [("Home", "/"), ("Discover", "/discover")]
    if project.category:
        steps.append((project.category.name, f"/discover?category={project.category.slug}"))
    demo = is_demo(project)
    money = f"{project.total_raised:,.0f} {project.currency} raised of {project.total_target:,.0f} {project.currency}"
    story = "".join(f"<p>{escape(part)}</p>" for part in project.details.split("\n") if part.strip())
    return Page(
        title=f"{Truncator(project.title).chars(60)} | {settings.SITE_NAME}",
        description=description,
        path=canonical,
        image=photos[0].url if photos else "",
        preload=photos[0].url if photos else "",
        index=not demo,  # the sample campaigns are fictional: they must not turn up in a search for real help
        data=[] if demo else [breadcrumbs(*steps, (project.title, canonical))],
        text=f"<h1>{escape(project.title)}</h1><p>{escape(money)}</p>{story}",
    )


def not_found(path):
    return Page(title=f"Page not found | {settings.SITE_NAME}", description="", path=path, index=False, status=404)


def page_for(path, params, user) -> Page:
    path = path if path == "/" else path.rstrip("/")
    if path == "/":
        return home_page()
    if path == "/discover":
        return discover_page(params)
    if path == "/find":
        return Page(
            title=f"Find a cause to support | {settings.SITE_NAME}",
            description="Say what you care about, in English or Arabic, and see the running campaigns in Egypt that match it.",
            path="/find",
            index=not params.get("q"),
        )
    if match := CAMPAIGN.match(path):
        return campaign_page(int(match[1]), path, user)
    if PRIVATE.match(path):
        return Page(path=path, index=False)
    return not_found(path)


def head(page: Page) -> str:
    url = absolute(quote(page.path, safe="/?=&-"))
    image = absolute(page.image or static("share.jpg"))
    tags = [
        f"<title>{escape(page.title)}</title>",
        f'<meta name="robots" content="{"index, follow, max-image-preview:large" if page.index else "noindex"}">',
    ]
    if page.description:
        tags.append(f'<meta name="description" content="{escape(page.description)}">')
    if page.index:
        tags.append(f'<link rel="canonical" href="{escape(url)}">')
    for name, value in {
        "og:type": "website",
        "og:site_name": settings.SITE_NAME,
        "og:title": page.title,
        "og:description": page.description,
        "og:url": url,
        "og:image": image,
    }.items():
        if value:
            tags.append(f'<meta property="{name}" content="{escape(value)}">')
    tags.append('<meta name="twitter:card" content="summary_large_image">')
    if page.preload:
        tags.append(f'<link rel="preload" as="image" fetchpriority="high" href="{escape(page.preload)}">')
    if settings.GOOGLE_SITE_VERIFICATION and page.path == "/":
        tags.append(f'<meta name="google-site-verification" content="{escape(settings.GOOGLE_SITE_VERIFICATION)}">')
    for item in page.data:
        # "<" as a JSON escape: text typed by a user can't close the script element.
        body = json.dumps(item, ensure_ascii=False).replace("<", "\\u003c")
        tags.append(f'<script type="application/ld+json">{body}</script>')
    return "\n    ".join(tags)


def render(html: str, page: Page) -> str:
    html = re.sub(r"<!--seo-->.*?<!--/seo-->", lambda _: head(page), html, count=1, flags=re.S)
    if page.text:
        html = html.replace('<div id="root"></div>', f'<div id="root"></div>\n    <noscript>{page.text}</noscript>', 1)
    return html


def sitemap() -> bytes:
    """Only addresses worth finding: public pages, causes with something running in them,
    and real campaigns, each with the date it last changed."""
    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")

    def add(path, changed=None):
        url = ET.SubElement(root, "url")
        ET.SubElement(url, "loc").text = absolute(quote(path, safe="/?=&-"))
        if changed:
            ET.SubElement(url, "lastmod").text = timezone.localtime(changed).date().isoformat()

    for path in ("/", "/discover", "/find"):
        add(path)
    real = Project.objects.public().filter(is_active=True).exclude(owner__email__endswith=f"@{DEMO_DOMAIN}")
    running = real.running().values("category")
    for category in Category.objects.filter(is_active=True, pk__in=running):
        add(f"/discover?category={category.slug}")
    for project in real.only("title", "updated_at").order_by("-updated_at")[:5000]:
        add(campaign_path(project), project.updated_at)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
