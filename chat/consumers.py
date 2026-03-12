import json
from channels.generic.websocket import AsyncWebsocketConsumer, AsyncJsonWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

from .models import Conversation, ConversationParticipant, Message
from .serializers import MessageSerializer
from .push import send_push_notifications


class VisitorConsumer(AsyncWebsocketConsumer):
    online_users = 0

    async def connect(self):
        VisitorConsumer.online_users += 1
        print("A visitor connected. Total online visitors:", VisitorConsumer.online_users)
        await self.accept()

        await self.channel_layer.group_add("visitors", self.channel_name)

        await self.channel_layer.group_send(
            "visitors",
            {"type": "send_count", "count": VisitorConsumer.online_users}
        )

    async def disconnect(self, close_code):   
        VisitorConsumer.online_users -= 1

        await self.channel_layer.group_send(
            "visitors",
            {"type": "send_count", "count": VisitorConsumer.online_users}
        )

    async def send_count(self, event):
        await self.send(text_data=json.dumps({"online": event["count"]}))


class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or user.is_anonymous:
            await self.close(code=4401)
            return

        self.user = user
        self.user_group = f"user_{user.id}"
        await self.channel_layer.group_add(self.user_group, self.channel_name)

        conversation_ids = await self._get_user_conversation_ids(user.id)
        for cid in conversation_ids:
            await self.channel_layer.group_add(f"chat_{cid}", self.channel_name)

        await self.accept()
        await self.send_json({
            "type": "connected",
            "user_id": user.id,
            "conversations": conversation_ids,
        })

    async def disconnect(self, close_code):
        if hasattr(self, "user_group"):
            await self.channel_layer.group_discard(self.user_group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        action = content.get("action")

        if action == "join":
            conversation_id = content.get("conversation_id")
            if not conversation_id:
                await self.send_json({"type": "error", "detail": "conversation_id required"})
                return
            ok = await self._is_participant(self.user.id, conversation_id)
            if not ok:
                await self.send_json({"type": "error", "detail": "Not a participant"})
                return
            await self.channel_layer.group_add(f"chat_{conversation_id}", self.channel_name)
            await self.send_json({"type": "joined", "conversation_id": conversation_id})
            return

        if action == "typing":
            conversation_id = content.get("conversation_id")
            if conversation_id:
                await self.channel_layer.group_send(
                    f"chat_{conversation_id}",
                    {
                        "type": "chat_message",
                        "payload": {
                            "type": "typing",
                            "conversation_id": conversation_id,
                            "user_id": self.user.id,
                        },
                    },
                )
            return

        if action == "mark_read":
            conversation_id = content.get("conversation_id")
            if conversation_id:
                await self._mark_read(self.user.id, conversation_id)
                await self.send_json({
                    "type": "read",
                    "conversation_id": conversation_id,
                    "user_id": self.user.id,
                    "read_at": timezone.now().isoformat(),
                })
            return

        if action == "send_message":
            conversation_id = content.get("conversation_id")
            text = (content.get("content") or "").strip()
            if not conversation_id or not text:
                await self.send_json({"type": "error", "detail": "conversation_id and content required"})
                return

            result = await self._create_message(self.user.id, conversation_id, text)
            if not result:
                await self.send_json({"type": "error", "detail": "Not a participant or invalid conversation"})
                return

            message_data, participant_ids = result
            payload = {
                "type": "message",
                "conversation_id": conversation_id,
                "message": message_data,
            }
            await self.channel_layer.group_send(
                f"chat_{conversation_id}",
                {"type": "chat_message", "payload": payload},
            )

            # realtime notifications to user groups
            notification_payload = {
                "type": "notification",
                "title": "New message",
                "body": text[:120],
                "data": {
                    "conversation_id": conversation_id,
                    "message_id": message_data["id"],
                    "sender_id": self.user.id,
                },
            }
            for uid in participant_ids:
                if uid == self.user.id:
                    continue
                await self.channel_layer.group_send(
                    f"user_{uid}",
                    {"type": "notification", "payload": notification_payload},
                )

            await database_sync_to_async(send_push_notifications)(
                [uid for uid in participant_ids if uid != self.user.id],
                title="New message",
                body=text[:120],
                data=notification_payload["data"],
            )
            return

        await self.send_json({"type": "error", "detail": "Unknown action"})

    async def chat_message(self, event):
        await self.send_json(event["payload"])

    async def notification(self, event):
        await self.send_json(event["payload"])

    @database_sync_to_async
    def _get_user_conversation_ids(self, user_id):
        return list(
            ConversationParticipant.objects.filter(user_id=user_id)
            .values_list("conversation_id", flat=True)
        )

    @database_sync_to_async
    def _is_participant(self, user_id, conversation_id):
        return ConversationParticipant.objects.filter(
            user_id=user_id, conversation_id=conversation_id
        ).exists()

    @database_sync_to_async
    def _mark_read(self, user_id, conversation_id):
        participant = ConversationParticipant.objects.filter(
            user_id=user_id, conversation_id=conversation_id
        ).first()
        if participant:
            participant.last_read_at = timezone.now()
            participant.save(update_fields=["last_read_at"])

    @database_sync_to_async
    def _create_message(self, user_id, conversation_id, content):
        conversation = Conversation.objects.filter(id=conversation_id).first()
        if not conversation:
            return None
        if not ConversationParticipant.objects.filter(conversation=conversation, user_id=user_id).exists():
            return None
        message = Message.objects.create(
            conversation=conversation,
            sender_id=user_id,
            content=content,
        )
        Conversation.objects.filter(id=conversation_id).update(updated_at=timezone.now())
        participant_ids = list(
            ConversationParticipant.objects.filter(conversation=conversation)
            .values_list("user_id", flat=True)
        )
        return MessageSerializer(message).data, participant_ids
