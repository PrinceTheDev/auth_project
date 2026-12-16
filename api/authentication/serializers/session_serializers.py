from rest_framework import serializers

from api.authentication.models import UserSession


class UserSessionSerializer(serializers.ModelSerializer):
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = UserSession
        fields = (
            "id",
            "device_name",
            "user_agent",
            "ip_address",
            "created_at",
            "last_used_at",
            "expires_at",
            "is_active",
            "revoked_at",
        )
        read_only_fields = fields
