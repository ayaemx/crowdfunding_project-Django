from django.conf import settings
from django.contrib import admin
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.urls import include, path, re_path
from django.views.decorators.cache import cache_control
from django.views.static import serve

from home.views import robots, security_txt, sitemap, spa

admin.site.site_header = f"{settings.SITE_NAME} administration"

api_patterns = [
    path("auth/", include("users.api_urls")),
    path("projects/", include("projects.api_urls")),
    path("categories/", include("categories.api_urls")),
    path("tags/", include("tags.api_urls")),
    path("comments/", include("comments.api_urls")),
    path("home/", include("home.api_urls")),
    path("moderation/", include("moderation.urls")),
    path("assistant/", include("assistant.urls")),
]



def ready(request):
    """/healthz says the process is alive; this says it can do its job (reach the database).
    They are separate so a database blip doesn't make the platform restart a healthy app."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"ok": False}, status=503)
    return JsonResponse({"ok": True})


urlpatterns = [
    path("healthz", lambda request: JsonResponse({"ok": True})),
    path("readyz", ready),
    path("robots.txt", robots),
    path("sitemap.xml", sitemap),
    path(".well-known/security.txt", security_txt),
    path("admin/", admin.site.urls),
    path("api/", include(api_patterns)),
]

if settings.DEBUG or not settings.STORAGES["default"]["BACKEND"].startswith("storages."):
    # Uploaded files from local disk (production normally uses object storage).
    # Each photo gets a new random name, so browsers may keep it for a week.
    media = cache_control(public=True, max_age=604_800)(serve)
    urlpatterns.append(re_path(r"^media/(?P<path>.*)$", media, {"document_root": settings.MEDIA_ROOT}))

# Everything else is a route in the React app.
urlpatterns.append(re_path(r"^(?!api/|admin/|static/|media/).*$", spa))
