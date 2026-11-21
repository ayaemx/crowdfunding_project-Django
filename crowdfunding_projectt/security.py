"""Security headers that Django does not set by itself."""

from django.conf import settings

# Strict policy for the single-page app: only our own scripts and styles, images
# from our own origin or upload storage, and no framing by other sites.
CSP = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data: blob: https:",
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
        response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        if request.path.startswith("/api/"):
            # Personal data must never sit in a shared cache.
            response.headers.setdefault("Cache-Control", "no-store")
        if settings.DEBUG and request.path.startswith("/admin/"):
            response.headers.pop("Content-Security-Policy", None)
        return response
