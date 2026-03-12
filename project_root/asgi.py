import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "project_root.settings")

from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack

django_asgi_app = get_asgi_application()

from ws_middleware.jwt import JWTAuthMiddleware
import chat.routing
import message.routing
import audio_call.routing

# Combine all websocket routes
websocket_urlpatterns = (
    chat.routing.websocket_urlpatterns +
    message.routing.websocket_urlpatterns + audio_call.routing.websocket_urlpatterns
)

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": JWTAuthMiddleware(
        AuthMiddlewareStack(
            URLRouter(websocket_urlpatterns)
        )
    ),
})
