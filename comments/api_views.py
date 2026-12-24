from django.db import transaction
from django.db.models import F, Prefetch
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from projects.models import Project

from .models import Comment, CommentReport
from .serializers import HIDE_AFTER_REPORTS, CommentCreateSerializer, CommentReportSerializer, CommentSerializer, listed


def visible_project(request, project_id):
    qs = Project.objects.all() if request.user.is_staff else Project.objects.public()
    return get_object_or_404(qs, pk=project_id)


class ProjectCommentsView(APIView):
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_throttles(self):
        self.throttle_scope = "write" if self.request.method == "POST" else None
        return super().get_throttles()

    def get(self, request, project_id):
        project = visible_project(request, project_id)
        comments = (
            project.comments.filter(parent=None)
            .select_related("user")
            .prefetch_related(Prefetch("replies", queryset=Comment.objects.select_related("user")))
            .order_by("-created_at")[:100]
        )
        my_reports = {}
        if request.user.is_authenticated:
            my_reports = dict(
                CommentReport.objects.filter(reporter=request.user, comment__project=project).values_list(
                    "comment_id", "admin_action"
                )
            )
        context = {"request": request, "my_reports": my_reports}
        data = CommentSerializer([c for c in comments if listed(c, my_reports)], many=True, context=context).data
        return Response(data)

    def post(self, request, project_id):
        project = visible_project(request, project_id)
        serializer = CommentCreateSerializer(data=request.data, context={"project": project, "request": request})
        serializer.is_valid(raise_exception=True)
        comment = serializer.save(project=project, user=request.user)
        return Response(CommentSerializer(comment, context={"request": request}).data, status=status.HTTP_201_CREATED)


class CommentDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, comment_id):
        comment = get_object_or_404(Comment, pk=comment_id)
        if comment.user_id != request.user.id and not request.user.is_staff:
            raise PermissionDenied("You can only delete your own comments.")
        comment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommentReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "report"

    def post(self, request, comment_id):
        comment = get_object_or_404(Comment, pk=comment_id)
        if comment.user_id == request.user.id:
            raise ValidationError({"detail": "You can't report your own comment."})
        if comment.reports.filter(reporter=request.user).exists():
            raise ValidationError({"detail": "You've already reported this comment."})
        serializer = CommentReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save(comment=comment, reporter=request.user)
            Comment.objects.filter(pk=comment.pk).update(report_count=F("report_count") + 1, is_reported=True)
            comment.refresh_from_db()
            if comment.report_count >= HIDE_AFTER_REPORTS and comment.moderation_status == "active":
                comment.moderation_status = "under_review"
                comment.save(update_fields=["moderation_status"])
        return Response({"detail": "Thanks. Our moderators will take a look."}, status=status.HTTP_201_CREATED)
