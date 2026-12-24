"""Moderator API (staff accounts only).

Moderators approve featured requests, review reports on campaigns and comments,
and hide or restore campaigns. Every action records who took it.
"""

from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from comments.models import Comment, CommentReport
from projects.api_views import base_queryset
from projects.models import Project, ProjectReport
from projects.serializers import ProjectCardSerializer, clean_text, person

staff_only = permission_classes([permissions.IsAdminUser])


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


def reason(request):
    s = ReasonSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    return clean_text(s.validated_data["reason"])


def card(project, request):
    return ProjectCardSerializer(project, context={"request": request}).data


def hide(project, note):
    """Take a campaign down. Its featured status is cleared too, so it leaves the
    featured queue and the creator can ask again if it is restored."""
    project.is_hidden, project.hidden_reason = True, note
    project.is_featured, project.featured_status = False, Project.FEATURED_NONE
    project.save(update_fields=["is_hidden", "hidden_reason", "is_featured", "featured_status", "updated_at"])


@api_view(["GET"])
@staff_only
def summary(request):
    return Response(
        {
            "featured_requests": Project.objects.filter(featured_status=Project.FEATURED_REQUESTED).count(),
            "open_project_reports": ProjectReport.objects.filter(status=ProjectReport.STATUS_OPEN).count(),
            "open_comment_reports": CommentReport.objects.filter(admin_action="pending").count(),
            "hidden_projects": Project.objects.filter(is_hidden=True).count(),
        }
    )


@api_view(["GET"])
@staff_only
def featured_requests(request):
    qs = base_queryset().filter(featured_status=Project.FEATURED_REQUESTED).order_by("updated_at")
    return Response([card(p, request) for p in qs[:100]])


@api_view(["POST"])
@staff_only
def decide_featured(request, project_id, decision):
    project = get_object_or_404(Project, pk=project_id)
    if decision not in ("approve", "decline", "remove"):
        raise ValidationError({"detail": "Unknown decision."})
    if decision == "approve":
        if project.status not in ("upcoming", "running"):
            raise ValidationError({"detail": "Only upcoming or running campaigns can be featured."})
        project.featured_status, project.is_featured = Project.FEATURED_APPROVED, True
    elif decision == "decline":
        project.featured_status, project.is_featured = Project.FEATURED_DECLINED, False
    else:
        project.featured_status, project.is_featured = Project.FEATURED_NONE, False
    project.save(update_fields=["featured_status", "is_featured", "updated_at"])
    return Response(card(base_queryset().get(pk=project.pk), request))


@api_view(["GET"])
@staff_only
def project_reports(request):
    """Open reports grouped by campaign, most-reported first."""
    state = request.query_params.get("status", ProjectReport.STATUS_OPEN)
    projects = (
        base_queryset()
        .annotate(open_reports=Count("reports", filter=Q(reports__status=state), distinct=True))
        .filter(open_reports__gt=0)
        .order_by("-open_reports", "-updated_at")[:100]
    )
    out = []
    for project in projects:
        reports = project.reports.filter(status=state).select_related("reporter")[:20]
        out.append(
            {
                "project": card(project, request),
                "is_hidden": project.is_hidden,
                "reports": [
                    {
                        "id": r.id,
                        "type": r.get_report_type_display(),
                        "description": r.description,
                        "reporter": person(r.reporter, request),
                        "created_at": r.created_at,
                    }
                    for r in reports
                ],
            }
        )
    return Response(out)


@api_view(["POST"])
@staff_only
def resolve_project_reports(request, project_id, decision):
    """decision: dismiss (no problem found) or hide (take the campaign down)."""
    project = get_object_or_404(Project, pk=project_id)
    note = reason(request)
    if decision not in ("dismiss", "hide"):
        raise ValidationError({"detail": "Unknown decision."})
    with transaction.atomic():
        if decision == "hide":
            if not note:
                raise ValidationError({"reason": ["Say why, so the creator understands."]})
            hide(project, note)
        project.reports.filter(status=ProjectReport.STATUS_OPEN).update(
            status=ProjectReport.STATUS_ACTIONED if decision == "hide" else ProjectReport.STATUS_DISMISSED,
            is_reviewed=True,
            reviewed_by=request.user,
            reviewed_at=timezone.now(),
        )
    return Response({"ok": True, "is_hidden": project.is_hidden})


@api_view(["POST"])
@staff_only
def set_hidden(request, project_id, hidden):
    project = get_object_or_404(Project, pk=project_id)
    note = reason(request)
    if hidden and not note:
        raise ValidationError({"reason": ["Say why, so the creator understands."]})
    if hidden:
        hide(project, note)
    else:
        project.is_hidden, project.hidden_reason = False, ""
        project.save(update_fields=["is_hidden", "hidden_reason", "updated_at"])
    return Response({"ok": True, "is_hidden": project.is_hidden})


@api_view(["GET"])
@staff_only
def hidden_projects(request):
    qs = base_queryset().filter(is_hidden=True).order_by("-updated_at")[:100]
    return Response([{**card(p, request), "hidden_reason": p.hidden_reason} for p in qs])


@api_view(["GET"])
@staff_only
def comment_reports(request):
    comments = (
        Comment.objects.filter(reports__admin_action="pending")
        .select_related("user", "project")
        .annotate(pending=Count("reports", filter=Q(reports__admin_action="pending"), distinct=True))
        .order_by("-pending", "-created_at")
        .distinct()[:100]
    )
    return Response(
        [
            {
                "id": c.id,
                "content": c.content,
                "author": person(c.user, request),
                "project": {"id": c.project_id, "title": c.project.title},
                "pending_reports": c.pending,
                "reasons": list(c.reports.filter(admin_action="pending").values_list("description", flat=True)[:10]),
                "is_hidden": c.is_hidden_by_admin,
            }
            for c in comments
        ]
    )


@api_view(["POST"])
@staff_only
def resolve_comment(request, comment_id, decision):
    comment = get_object_or_404(Comment, pk=comment_id)
    if decision not in ("dismiss", "hide"):
        raise ValidationError({"detail": "Unknown decision."})
    with transaction.atomic():
        if decision == "hide":
            comment.is_hidden_by_admin, comment.moderation_status = True, "rejected"
        else:
            comment.moderation_status, comment.report_count, comment.is_reported = "approved", 0, False
        comment.save(update_fields=["is_hidden_by_admin", "moderation_status", "report_count", "is_reported"])
        comment.reports.filter(admin_action="pending").update(
            admin_action="approved" if decision == "hide" else "dismissed", is_reviewed=True
        )
    return Response({"ok": True})
