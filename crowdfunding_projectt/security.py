"""Security headers that Django does not set by itself."""

from django.conf import settings
from django.http import JsonResponse



def _image_hosts():
    """Our own origin, plus the upload storage when one is configured."""
    options = settings.STORAGES["default"].get("OPTIONS", {})
    host = options.get("custom_domain") or (options.get("endpoint_url") or "").removeprefix("https://")
    return f" https://{host.split('/')[0]}" if host else ""


# Strict policy for the single-page app: only our own scripts and styles, images
# from our own origin or upload storage, and no framing by other sites.
CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        f"img-src 'self' data: blob:{_image_hosts()}",
        "font-src 'self'",
        "connect-src 'self'",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "object-src 'none'",
    ]
)


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if "%00" in request.META.get("QUERY_STRING", ""):
            # A NUL byte never comes from a real visitor, and Postgres refuses it with an error.
            response = JsonResponse({"error": {"code": "invalid", "message": "Invalid request."}}, status=400)
        else:
            response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        if request.path.startswith("/api/"):
            # Personal data must never sit in a shared cache.
            response.headers.setdefault("Cache-Control", "no-store")
            # Data for our own pages: other sites can't embed it, search engines don't list
            # it. (robots.txt must NOT block /api/: Google needs it to render the pages.)
            response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
            response.headers.setdefault("X-Robots-Tag", "noindex")
        if settings.DEBUG and request.path.startswith("/admin/"):
            response.headers.pop("Content-Security-Policy", None)
        return response
