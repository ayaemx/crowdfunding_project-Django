import json
import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase, override_settings

from home import seo

from .helpers import category, client_for, make_project, make_user

INDEX = '<html><head><!--seo--><title>old</title><!--/seo--></head><body><div id="root"></div></body></html>'


@override_settings(SITE_URL="https://ezwa.example")
class SeoTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.test")

    def page(self, address, user=None):
        """The page as a crawler gets it, without needing a built frontend."""
        path, _, query = address.partition("?")
        request = client_for(user).get("/healthz", dict(p.split("=") for p in query.split("&")) if query else {}).wsgi_request
        found = seo.page_for(path, request.GET, request.user)
        return found, "" if found.redirect else seo.render(INDEX, found)

    def test_each_campaign_has_its_own_title_address_and_content(self):
        project = make_project(self.owner, title="Clean water for Minya", summary="Two wells for 600 families.")
        page, html = self.page(f"/campaigns/{project.pk}-clean-water-for-minya")
        self.assertEqual(page.status, 200)
        self.assertIn("<title>Clean water for Minya | Ezwa</title>", html)
        self.assertIn('content="Two wells for 600 families."', html)
        self.assertIn(f'rel="canonical" href="https://ezwa.example/campaigns/{project.pk}-clean-water-for-minya"', html)
        self.assertRegex(html, r'og:image" content="https://ezwa.example/media/project_pictures/')
        self.assertIn("<noscript><h1>Clean water for Minya</h1>", html)
        crumbs = json.loads(re.search(r'ld\+json">(.*?)</script>', html)[1])
        self.assertEqual(crumbs["itemListElement"][-1]["name"], "Clean water for Minya")

    def test_old_and_renamed_links_move_to_the_current_address(self):
        project = make_project(self.owner, title="مياه نظيفة للمنيا")
        for old in (f"/campaigns/{project.pk}", f"/campaigns/{project.pk}-an-old-name"):
            self.assertEqual(self.page(old)[0].redirect, f"/campaigns/{project.pk}-مياه-نظيفة-للمنيا")
        response = self.client.get(f"/campaigns/{project.pk}?utm_source=linkedin")
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response.url.isascii() and response.url.endswith("?utm_source=linkedin"))

    def test_pages_that_do_not_exist_say_so(self):
        hidden = make_project(self.owner, is_hidden=True)
        for path in ("/nope", "/campaigns/999999", "/wp-login.php", f"/campaigns/{hidden.pk}"):
            page, html = self.page(path)
            self.assertEqual(page.status, 404, path)
            self.assertIn('content="noindex"', html)
        self.assertNotIn(hidden.title, self.page(f"/campaigns/{hidden.pk}")[1])
        self.assertEqual(self.page(f"/campaigns/{hidden.pk}", self.owner)[0].status, 200)

    def test_a_campaign_title_cannot_inject_html(self):
        attack = '</title><script>alert(1)</script>"><img src=x onerror=alert(1)>'
        project = make_project(self.owner, title=attack, summary=attack, details=attack * 3)
        html = self.page(seo.campaign_path(project))[1]
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<img", html)
        self.assertEqual(html.count("</script>"), 1)  # only the structured data's own

    def test_fictional_campaigns_stay_out_of_search(self):
        real = make_project(self.owner, title="Real one", category=category("Health"))
        demo = make_project(make_user("x.y@demo.ezwa.example"), title="Sample one")
        self.assertIn('content="noindex"', self.page(seo.campaign_path(demo))[1])
        xml = self.client.get("/sitemap.xml").content.decode()
        self.assertIn(f"https://ezwa.example/campaigns/{real.pk}-real-one", xml)
        self.assertIn("/discover?category=health", xml)
        self.assertNotIn("sample-one", xml)

    def test_filtered_lists_point_to_one_address(self):
        category("Health")
        page, html = self.page("/discover?category=health&sort=popular&page=2")
        self.assertIn("Health campaigns in Egypt", page.title)
        self.assertIn('rel="canonical" href="https://ezwa.example/discover?category=health"', html)
        self.assertIn('content="noindex"', self.page("/discover?search=anything")[1])

    def test_the_server_knows_every_page_of_the_app(self):
        app = (Path(settings.BASE_DIR) / "frontend/src/App.jsx").read_text()
        project = make_project(self.owner, title="A")
        for route in re.findall(r'<Route path="(/[^"]*)"', app):
            path = route.replace(":id", f"{project.pk}-a")
            self.assertEqual(self.page(path)[0].status, 200, route)

    def test_crawlers_can_render_but_not_list_the_api(self):
        self.assertNotIn("Disallow", self.client.get("/robots.txt").content.decode())
        self.assertEqual(self.client.get("/api/categories/").headers["X-Robots-Tag"], "noindex")

    def test_security_txt(self):
        text = self.client.get("/.well-known/security.txt").content.decode()
        self.assertRegex(text, r"Contact: https://\S+\nExpires: \d{4}-\d\d-\d\dT00:00:00Z")
