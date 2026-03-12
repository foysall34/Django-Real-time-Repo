from uuid import UUID
from django.db.models import Count
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Conversation, ConversationParticipant, Message, PushDevice
from .serializers import ConversationSerializer, MessageSerializer, PushDeviceSerializer
from .realtime import broadcast_to_conversation, broadcast_notification_to_user
from .push import send_push_notifications

User = get_user_model()

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_conversations(request):
    qs = Conversation.objects.filter(participants__user=request.user).order_by("-updated_at")
    serializer = ConversationSerializer(qs, many=True, context={"request": request})
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_direct_conversation(request):
    other_user_id = request.data.get("user_id")
    if not other_user_id:
        return Response({"detail": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST)
    if not User.objects.filter(id=other_user_id).exists():
        return Response({"detail": "user_id not found"}, status=status.HTTP_404_NOT_FOUND)

    qs = (
        Conversation.objects.filter(type=Conversation.TYPE_DIRECT)
        .filter(participants__user=request.user)
        .filter(participants__user_id=other_user_id)
        .annotate(pcount=Count("participants"))
        .filter(pcount=2)
    )
    existing = qs.first()
    if existing:
        serializer = ConversationSerializer(existing, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    conversation = Conversation.objects.create(type=Conversation.TYPE_DIRECT, created_by=request.user)
    ConversationParticipant.objects.create(conversation=conversation, user=request.user, is_admin=True)
    ConversationParticipant.objects.create(conversation=conversation, user_id=other_user_id, is_admin=False)

    serializer = ConversationSerializer(conversation, context={"request": request})
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def create_group_conversation(request):
    name = request.data.get("name", "").strip()
    member_ids = request.data.get("member_ids", [])
    if not name:
        return Response({"detail": "name is required"}, status=status.HTTP_400_BAD_REQUEST)
    if not isinstance(member_ids, list) or not member_ids:
        return Response({"detail": "member_ids must be a non-empty list"}, status=status.HTTP_400_BAD_REQUEST)

    conversation = Conversation.objects.create(
        type=Conversation.TYPE_GROUP, name=name, created_by=request.user
    )
    ConversationParticipant.objects.create(conversation=conversation, user=request.user, is_admin=True)
    valid_users = set(User.objects.filter(id__in=member_ids).values_list("id", flat=True))
    for uid in valid_users:
        if uid == request.user.id:
            continue
        ConversationParticipant.objects.get_or_create(
            conversation=conversation, user_id=uid, defaults={"is_admin": False}
        )

    serializer = ConversationSerializer(conversation, context={"request": request})
    return Response(serializer.data, status=status.HTTP_201_CREATED)


def _parse_before_param(before):
    if not before:
        return None
    # try UUID (message id)
    try:
        return UUID(str(before))
    except Exception:
        return None


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def conversation_messages(request, conversation_id):
    conversation = get_object_or_404(Conversation, id=conversation_id)
    if not conversation.participants.filter(user=request.user).exists():
        return Response({"detail": "Not a participant"}, status=status.HTTP_403_FORBIDDEN)

    if request.method == "GET":
        limit = int(request.query_params.get("limit", 50))
        limit = min(max(limit, 1), 200)
        before = request.query_params.get("before")
        messages = Message.objects.filter(conversation=conversation).order_by("-created_at")
        before_uuid = _parse_before_param(before)
        if before_uuid:
            before_msg = Message.objects.filter(id=before_uuid).first()
            if before_msg:
                messages = messages.filter(created_at__lt=before_msg.created_at)
        messages = messages[:limit]
        serializer = MessageSerializer(messages, many=True)
        return Response(serializer.data)

    # POST: send message
    content = request.data.get("content", "").strip()
    if not content:
        return Response({"detail": "content is required"}, status=status.HTTP_400_BAD_REQUEST)

    message = Message.objects.create(
        conversation=conversation,
        sender=request.user,
        content=content,
    )
    conversation.updated_at = timezone.now()
    conversation.save(update_fields=["updated_at"])

    payload = {
        "type": "message",
        "conversation_id": str(conversation.id),
        "message": MessageSerializer(message).data,
    }
    broadcast_to_conversation(conversation.id, payload)

    # notify other users
    participant_ids = list(conversation.participants.exclude(user=request.user).values_list("user_id", flat=True))
    notification_payload = {
        "type": "notification",
        "title": "New message",
        "body": content[:120],
        "data": {
            "conversation_id": str(conversation.id),
            "message_id": str(message.id),
            "sender_id": request.user.id,
        },
    }
    for uid in participant_ids:
        broadcast_notification_to_user(uid, notification_payload)

    send_push_notifications(
        participant_ids,
        title="New message",
        body=content[:120],
        data=notification_payload["data"],
    )

    return Response(MessageSerializer(message).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_read(request, conversation_id):
    conversation = get_object_or_404(Conversation, id=conversation_id)
    participant = conversation.participants.filter(user=request.user).first()
    if not participant:
        return Response({"detail": "Not a participant"}, status=status.HTTP_403_FORBIDDEN)

    participant.last_read_at = timezone.now()
    participant.save(update_fields=["last_read_at"])
    return Response({"status": "ok", "last_read_at": participant.last_read_at})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def register_device(request):
    serializer = PushDeviceSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    token = serializer.validated_data["token"]
    platform = serializer.validated_data.get("platform", "web")
    device, _ = PushDevice.objects.update_or_create(
        token=token, defaults={"user": request.user, "platform": platform}
    )
    return Response(PushDeviceSerializer(device).data, status=status.HTTP_201_CREATED)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def unregister_device(request, device_id):
    device = get_object_or_404(PushDevice, id=device_id, user=request.user)
    device.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)
