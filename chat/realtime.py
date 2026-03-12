from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer


def broadcast_to_conversation(conversation_id, payload):
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"chat_{conversation_id}",
        {"type": "chat_message", "payload": payload},
    )


def broadcast_notification_to_user(user_id, payload):
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"user_{user_id}",
        {"type": "notification", "payload": payload},
    )
