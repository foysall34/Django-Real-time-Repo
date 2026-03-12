from django.contrib import admin

# Register your models here.
from .models import CallParticipant , CallSession

@admin.register(CallSession)
class CallSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'caller', 'callee', 'call_type', 'status', 'created_at')
    list_filter = ('call_type', 'status', 'created_at')
    search_fields = ('caller__username', 'callee__username', 'channel_name')