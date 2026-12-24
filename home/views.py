from datetime import timedelta
from functools import lru_cache
from urllib.parse import quote

from django.conf import settings
from django.http import HttpResponse, HttpResponsePermanentRedirect
from django.utils import timezone
from django.views.decorators.cache import cache_control
from django.views.decorators.csrf import ensure_csrf_cookie

from . import seo


@lru_cache(maxsize=2)
def _index_html(path, changed):  # `changed` makes a rebuilt frontend show up without a restart
    return path.read_text(encoding="utf-8")


@ensure_csrf_cookie
def spa(request):
    """The React app's page for any non-API address, with the head filled in for that address."""
    page = seo.page_for(request.path, request.GET, request.user)
    if page.redirect:
        query = request.META.get("QUERY_STRING")
        return HttpResponsePermanentRedirect(quote(page.redirect) + (f"?{query}" if query else ""))
    index = settings.FRONTEND_DIST / "index.html"
    if not index.exists():
        return HttpResponse(
            "The frontend is not built yet. Run `npm run build` in frontend/, or use the Vite dev server.",
            content_type="text/plain",
            status=503,
        )
    html = seo.render(_index_html(index, index.stat().st_mtime), page)
    response = HttpResponse(html, content_type="text/html; charset=utf-8", status=page.status)
    response.headers["Cache-Control"] = "no-cache"  # always ask: it names the current build's files
    return response


@cache_control(public=True, max_age=3600)
def robots(request):
    # /api/ is not blocked on purpose: Google needs it to render the pages. The API answers
    # with "X-Robots-Tag: noindex" instead, and private pages carry a noindex tag that a
    # crawler could never read if it were blocked here.
    return HttpResponse(f"User-agent: *\nAllow: /\n\nSitemap: {settings.SITE_URL}/sitemap.xml\n", content_type="text/plain")


@cache_control(public=True, max_age=3600)
def sitemap(request):
    return HttpResponse(seo.sitemap(), content_type="application/xml")


@cache_control(public=True, max_age=86400)
def security_txt(request):
    """RFC 9116: where to report a vulnerability."""
    expires = (timezone.now() + timedelta(days=180)).strftime("%Y-%m-%dT00:00:00Z")
    return HttpResponse(
        f"Contact: {settings.SECURITY_CONTACT}\nExpires: {expires}\nPreferred-Languages: en, ar\n"
        f"Canonical: {settings.SITE_URL}/.well-known/security.txt\n",
        content_type="text/plain",
    )
