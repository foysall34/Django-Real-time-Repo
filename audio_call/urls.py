from django.urls import path
from .views import CallStartAPIView, CallActionAPIView, CallTokenAPIView

urlpatterns = [
    path("calls/start/", CallStartAPIView.as_view(), name="call-start"),
    path("calls/<uuid:call_id>/action/", CallActionAPIView.as_view(), name="call-action"),
    path("calls/<uuid:call_id>/token/", CallTokenAPIView.as_view(), name="call-token"),
]