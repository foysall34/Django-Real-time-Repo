import random
from dataclasses import dataclass
from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from agora_token_builder import RtcTokenBuilder


@dataclass
class AgoraTokenResult:
    token: str
    channel_name: str
    agora_uid: int
    expires_at: object


def pick_agora_uid_for_user(user) -> int:
    # user.id int হলে সেটাই use; না হলে random
    if isinstance(getattr(user, "id", None), int) and user.id > 0:
        return user.id
    return random.randint(100000, 999999999)


def generate_agora_rtc_token(channel_name: str, agora_uid: int, is_publisher: bool = True) -> AgoraTokenResult:
    if not settings.AGORA_APP_ID or not settings.AGORA_APP_CERTIFICATE:
        raise ValueError("AGORA_APP_ID / AGORA_APP_CERTIFICATE missing")

    expire_seconds = getattr(settings, "AGORA_TOKEN_EXPIRE_SECONDS", 3600)
    now = timezone.now()
    expire_ts = int((now + timedelta(seconds=expire_seconds)).timestamp())

    role = 1 if is_publisher else 2  # publisher/subscriber

    token = RtcTokenBuilder.buildTokenWithUid(
        settings.AGORA_APP_ID,
        settings.AGORA_APP_CERTIFICATE,
        channel_name,
        agora_uid,
        role,
        expire_ts,
    )

    return AgoraTokenResult(token=token, channel_name=channel_name, agora_uid=agora_uid, expires_at=now + timedelta(seconds=expire_seconds))