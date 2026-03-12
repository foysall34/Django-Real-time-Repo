
from django.urls import path
from . import views


urlpatterns = [
    path("conversations/", views.list_conversations, name="chat-conversations"),
    path("conversations/direct/", views.create_direct_conversation, name="chat-conversation-direct"),
    path("conversations/group/", views.create_group_conversation, name="chat-conversation-group"),
    path("conversations/<uuid:conversation_id>/messages/", views.conversation_messages, name="chat-messages"),
    path("conversations/<uuid:conversation_id>/read/", views.mark_read, name="chat-mark-read"),
    path("devices/", views.register_device, name="chat-device-register"),
    path("devices/<int:device_id>/", views.unregister_device, name="chat-device-unregister"),
] 
