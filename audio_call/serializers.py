from django.contrib.auth import get_user_model
from rest_framework import serializers
from .models import CallSession, CallType

User = get_user_model()


class CallStartSerializer(serializers.Serializer):
    callee_id = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), source="callee")
    call_type = serializers.ChoiceField(choices=CallType.choices, default=CallType.AUDIO)


class CallActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["accept", "reject", "end"])


class TokenRequestSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=["publisher", "subscriber"], default="publisher")


class CallSessionSerializer(serializers.ModelSerializer):
    caller_id = serializers.IntegerField(source="caller.id", read_only=True)
    callee_id = serializers.IntegerField(source="callee.id", read_only=True)

    class Meta:
        model = CallSession
        fields = [
            "id", "caller_id", "callee_id",
            "channel_name", "call_type", "status",
            "created_at", "accepted_at", "ended_at",
            "duration_seconds",
        ]
        read_only_fields = fields