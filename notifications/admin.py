from django.contrib import admin
from .models import Notification

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "notification_type",
        "target_role",
        "is_read",
        "created_at",
    )
    list_filter = ("notification_type", "target_role", "is_read")
    search_fields = ("title", "message")
