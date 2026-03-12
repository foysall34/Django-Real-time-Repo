import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


class CallStatus(models.TextChoices):
    RINGING = "ringing", "Ringing"
    ACCEPTED = "accepted", "Accepted"
    REJECTED = "rejected", "Rejected"
    MISSED = "missed", "Missed"
    ENDED = "ended", "Ended"


class CallType(models.TextChoices):
    AUDIO = "audio", "Audio"
    VIDEO = "video", "Video"


class CallSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    caller = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="outgoing_calls"
    )
    callee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="incoming_calls"
    )
    channel_name = models.CharField(max_length=128, unique=True, db_index=True)
    call_type = models.CharField(max_length=16, choices=CallType.choices, default=CallType.AUDIO)
    status = models.CharField(max_length=16, choices=CallStatus.choices, default=CallStatus.RINGING)
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    ended_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="ended_calls"
    )
    duration_seconds = models.PositiveIntegerField(default=0)

    def mark_accepted(self):
        if self.status != CallStatus.RINGING:
            return
        self.status = CallStatus.ACCEPTED
        self.accepted_at = timezone.now()
        self.save(update_fields=["status", "accepted_at"])

    def mark_ended(self, ended_by_user=None):
        if self.status in [CallStatus.ENDED, CallStatus.REJECTED, CallStatus.MISSED]:
            return
        self.status = CallStatus.ENDED
        self.ended_at = timezone.now()
        self.ended_by = ended_by_user
        start_time = self.accepted_at or self.created_at
        self.duration_seconds = int((self.ended_at - start_time).total_seconds())
        self.save(update_fields=["status", "ended_at", "ended_by", "duration_seconds"])


class CallParticipant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    call = models.ForeignKey(CallSession, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    agora_uid = models.PositiveIntegerField()
    joined_at = models.DateTimeField(null=True, blank=True)
    left_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("call", "user")


class CallTokenLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    call = models.ForeignKey(CallSession, on_delete=models.CASCADE, related_name="token_logs")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    agora_uid = models.PositiveIntegerField()
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
 
