from django.urls import path

from . import views as v

urlpatterns = [
    path("summary/", v.summary),
    path("featured/", v.featured_requests),
    path("featured/<int:project_id>/<str:decision>/", v.decide_featured),
    path("reports/", v.project_reports),
    path("reports/<int:project_id>/<str:decision>/", v.resolve_project_reports),
    path("hidden/", v.hidden_projects),
    path("projects/<int:project_id>/hide/", v.set_hidden, {"hidden": True}),
    path("projects/<int:project_id>/unhide/", v.set_hidden, {"hidden": False}),
    path("comments/", v.comment_reports),
    path("comments/<int:comment_id>/<str:decision>/", v.resolve_comment),
]
