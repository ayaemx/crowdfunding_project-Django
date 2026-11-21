from rest_framework import serializers

from projects.serializers import clean_text, person

from .models import Comment, CommentReport

HIDE_AFTER_REPORTS = 3


def visible(comment) -> bool:
    return not comment.is_hidden_by_admin and comment.moderation_status != "rejected" and comment.report_count < HIDE_AFTER_REPORTS


class CommentSerializer(serializers.ModelSerializer):
    author = serializers.SerializerMethodField()
    replies = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = ["id", "content", "author", "created_at", "parent", "replies", "can_delete"]

    def get_author(self, obj):
        return person(obj.user, self.context.get("request"))

    def get_can_delete(self, obj):
        user = getattr(self.context.get("request"), "user", None)
        return bool(user and user.is_authenticated and (user.id == obj.user_id or user.is_staff))

    def get_replies(self, obj):
        if obj.parent_id is not None:
            return []
        replies = [r for r in obj.replies.all() if visible(r)]
        replies.sort(key=lambda r: r.created_at)
        return CommentSerializer(replies, many=True, context=self.context).data


class CommentCreateSerializer(serializers.ModelSerializer):
    content = serializers.CharField(min_length=2, max_length=1000)

    class Meta:
        model = Comment
        fields = ["content", "parent"]

    def validate_content(self, value):
        value = clean_text(value)
        if len(value) < 2:
            raise serializers.ValidationError("Write a little more.")
        return value

    def validate_parent(self, parent):
        project = self.context["project"]
        if parent is None:
            return None
        if parent.project_id != project.id:
            raise serializers.ValidationError("You can only reply to comments on this campaign.")
        if parent.parent_id is not None:
            raise serializers.ValidationError("Replies can't be nested further.")
        if not visible(parent):
            raise serializers.ValidationError("That comment is no longer available.")
        return parent


class CommentReportSerializer(serializers.ModelSerializer):
    description = serializers.CharField(min_length=5, max_length=500)

    class Meta:
        model = CommentReport
        fields = ["report_type", "description"]

    def validate_description(self, value):
        return clean_text(value)
