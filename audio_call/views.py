import uuid
from django.db import transaction
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions, status

from .models import CallSession, CallStatus, CallParticipant, CallTokenLog
from .serializers import CallStartSerializer, CallSessionSerializer, CallActionSerializer, TokenRequestSerializer
from .agora import pick_agora_uid_for_user, generate_agora_rtc_token
from .real_time import emit_to_user


def make_channel_name(call_id) -> str:
    return f"call_{call_id}"


class CallStartAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        ser = CallStartSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        callee = ser.validated_data["callee"]
        call_type = ser.validated_data["call_type"]

        if callee == request.user:
            return Response({"detail": "You cannot call yourself."}, status=400)

        call_id = uuid.uuid4()
        call = CallSession.objects.create(
            id=call_id,
            caller=request.user,
            callee=callee,
            channel_name=make_channel_name(call_id),
            call_type=call_type,
            status=CallStatus.RINGING,
        )

        # Create participants + uid
        caller_uid = pick_agora_uid_for_user(request.user)
        callee_uid = pick_agora_uid_for_user(callee)
        CallParticipant.objects.create(call=call, user=request.user, agora_uid=caller_uid)
        CallParticipant.objects.create(call=call, user=callee, agora_uid=callee_uid)

        # Realtime -> callee incoming ringing
        emit_to_user(callee.id, {
            "type": "call_ringing",
            "call_id": str(call.id),
            "from_user_id": request.user.id,
            "channel_name": call.channel_name,
            "call_type": call.call_type,
            "status": call.status,
        })

        return Response(CallSessionSerializer(call).data, status=status.HTTP_201_CREATED)


class CallActionAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, call_id):
        call = CallSession.objects.select_for_update().get(id=call_id)

        if request.user not in [call.caller, call.callee]:
            return Response({"detail": "Not allowed."}, status=403)

        ser = CallActionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        action = ser.validated_data["action"]

        if action == "accept":
            if request.user != call.callee:
                return Response({"detail": "Only callee can accept."}, status=403)
            if call.status != CallStatus.RINGING:
                return Response({"detail": f"Cannot accept. Status={call.status}"}, status=400)

            call.status = CallStatus.ACCEPTED
            call.accepted_at = timezone.now()
            call.save(update_fields=["status", "accepted_at"])

            # Realtime -> both
            payload = {"type": "call_accepted", "call_id": str(call.id), "by_user_id": request.user.id}
            emit_to_user(call.caller.id, payload)
            emit_to_user(call.callee.id, payload)

            return Response(CallSessionSerializer(call).data)

        if action == "reject":
            if request.user != call.callee:
                return Response({"detail": "Only callee can reject."}, status=403)
            if call.status != CallStatus.RINGING:
                return Response({"detail": f"Cannot reject. Status={call.status}"}, status=400)

            call.status = CallStatus.REJECTED
            call.ended_at = timezone.now()
            call.ended_by = request.user
            call.duration_seconds = 0
            call.save(update_fields=["status", "ended_at", "ended_by", "duration_seconds"])

            payload = {"type": "call_rejected", "call_id": str(call.id), "by_user_id": request.user.id}
            emit_to_user(call.caller.id, payload)
            emit_to_user(call.callee.id, payload)

            return Response(CallSessionSerializer(call).data)

        if action == "end":
            call.mark_ended(ended_by_user=request.user)

            payload = {"type": "call_ended", "call_id": str(call.id), "ended_by": request.user.id}
            emit_to_user(call.caller.id, payload)
            emit_to_user(call.callee.id, payload)

            return Response(CallSessionSerializer(call).data)

        return Response({"detail": "Invalid action."}, status=400)


class CallTokenAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, call_id):
        call = CallSession.objects.select_for_update().get(id=call_id)

        if request.user not in [call.caller, call.callee]:
            return Response({"detail": "Not allowed."}, status=403)

        if call.status not in [CallStatus.RINGING, CallStatus.ACCEPTED]:
            return Response({"detail": f"Cannot issue token. Status={call.status}"}, status=400)

        req = TokenRequestSerializer(data=request.data)
        req.is_valid(raise_exception=True)
        role = req.validated_data["role"]
        is_publisher = (role == "publisher")

        participant = CallParticipant.objects.get(call=call, user=request.user)
        token_res = generate_agora_rtc_token(
            channel_name=call.channel_name,
            agora_uid=participant.agora_uid,
            is_publisher=is_publisher,
        )

        CallTokenLog.objects.create(
            call=call,
            user=request.user,
            agora_uid=participant.agora_uid,
            expires_at=token_res.expires_at,
        )

        return Response({
            "token": token_res.token,
            "channel_name": token_res.channel_name,
            "agora_uid": token_res.agora_uid,
            "expires_at": token_res.expires_at,
        })