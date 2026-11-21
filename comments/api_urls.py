from django.urls import path

from .api_views import CommentDetailView, CommentReportView, ProjectCommentsView

urlpatterns = [
    path("project/<int:project_id>/", ProjectCommentsView.as_view(), name="project-comments"),
    path("<int:comment_id>/", CommentDetailView.as_view(), name="comment-detail"),
    path("<int:comment_id>/report/", CommentReportView.as_view(), name="comment-report"),
]
