from django.contrib.auth import get_user_model
from rest_framework import serializers
from .models import Conversation, ConversationParticipant, Message, PushDevice

User = get_user_model()


class UserSimpleSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "username")


class MessageSerializer(serializers.ModelSerializer):
    sender = UserSimpleSerializer(read_only=True)
    sender_id = serializers.IntegerField(source="sender.id", read_only=True)

    class Meta:
        model = Message
        fields = (
            "id",
            "conversation_id",
            "sender_id",
            "sender",
            "message_type",
            "content",
            "created_at",
            "updated_at",
        )


class ConversationParticipantSerializer(serializers.ModelSerializer):
    user = UserSimpleSerializer(read_only=True)
    user_id = serializers.IntegerField(source="user.id", read_only=True)

    class Meta:
        model = ConversationParticipant
        fields = ("user_id", "user", "is_admin", "joined_at", "last_read_at")


class ConversationSerializer(serializers.ModelSerializer):
    participants = ConversationParticipantSerializer(many=True, read_only=True)
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = (
            "id",
            "type",
            "name",
            "created_by_id",
            "created_at",
            "updated_at",
            "participants",
            "last_message",
            "unread_count",
        )

    def get_last_message(self, obj):
        msg = obj.messages.order_by("-created_at").first()
        return MessageSerializer(msg).data if msg else None

    def get_unread_count(self, obj):
        request = self.context.get("request")
        if not request or not request.user or request.user.is_anonymous:
            return 0
        participant = obj.participants.filter(user=request.user).first()
        if not participant:
            return 0
        qs = obj.messages.exclude(sender=request.user)
        if participant.last_read_at:
            qs = qs.filter(created_at__gt=participant.last_read_at)
        return qs.count()


class PushDeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = PushDevice
        fields = ("id", "token", "platform", "created_at", "last_seen_at")
