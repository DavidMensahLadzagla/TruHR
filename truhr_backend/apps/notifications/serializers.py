from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "id",
            "type",
            "priority",
            "title",
            "message",
            "action_url",
            "is_read",
            "read_at",
            "related_object_type",
            "related_object_id",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]
