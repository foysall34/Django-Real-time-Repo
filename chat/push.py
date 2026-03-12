from .models import PushDevice


def send_push_notifications(user_ids, title, body, data=None):
    """
    Push notification stub.
    Replace this with FCM/APNS/WebPush integration.
    """
    data = data or {}
    devices = PushDevice.objects.filter(user_id__in=user_ids)
    # For now we just return tokens to confirm "push support" wiring
    return {
        "sent_to": devices.count(),
        "tokens": list(devices.values_list("token", flat=True)),
        "title": title,
        "body": body,
        "data": data,
    }
