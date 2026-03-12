import json
from channels.generic.websocket import AsyncWebsocketConsumer

class CallConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or user.is_anonymous:
            print("CallConsumer.connect: anonymous user, closing")
            await self.close(code=4401)
            return

        self.group_name = f"user_{user.id}"
        print(f"CallConsumer.connect: user_id={user.id}, group={self.group_name}")
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send(text_data=json.dumps({"type": "connected", "user_id": user.id}))

    async def disconnect(self, close_code):
        print(f"CallConsumer.disconnect: close_code={close_code}, group={getattr(self, 'group_name', None)}")
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def call_event(self, event):
        await self.send(text_data=json.dumps(event["payload"]))
