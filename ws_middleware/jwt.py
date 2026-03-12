from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework_simplejwt.exceptions import TokenError

User = get_user_model()

@database_sync_to_async
def get_user(user_id):
    try:
        return User.objects.get(id=user_id)
    except User.DoesNotExist:
        return None


class JWTAuthMiddleware:
    """
    Reads ?token=... from querystring, validates SimpleJWT access token,
    sets scope['user'].
    """
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        scope["user"] = AnonymousUser()

        qs = parse_qs(scope.get("query_string", b"").decode())
        token = (qs.get("token") or [None])[0]

        if token:
            try:
                access = AccessToken(token)
                user_id = access.get("user_id")
                user = await get_user(user_id)
                if user:
                    scope["user"] = user
            except TokenError:
                scope["user"] = AnonymousUser()

        return await self.inner(scope, receive, send)


def JWTAuthMiddlewareStack(inner):
    return JWTAuthMiddleware(inner)