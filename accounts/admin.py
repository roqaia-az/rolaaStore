from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from .models import User


# ✅ Admin Actions
@admin.action(description="🚫 Block users from placing orders")
def block_users_orders(modeladmin, request, queryset):
    updated = queryset.update(is_order_blocked=True)
    messages.warning(request, f"{updated} user(s) are now BLOCKED from placing orders.")


@admin.action(description="✅ Unblock users (allow orders)")
def unblock_users_orders(modeladmin, request, queryset):
    updated = queryset.update(is_order_blocked=False)
    messages.success(request, f"{updated} user(s) are now UNBLOCKED and can place orders.")


class CustomUserAdmin(UserAdmin):
    model = User

    # ✅ عرض الحقول الإضافية في صفحة تعديل المستخدم
    fieldsets = UserAdmin.fieldsets + (
        ("Extra Info", {
            "fields": (
                "full_name",
                "points_balance",
                "last_address_city",
                "last_address_street",
                "last_address_house_number",
                "last_phone_number",
                "is_blacklisted",
                "is_order_blocked",      # ✅ NEW
                "failed_cod_attempts",
            )
        }),
    )

    # ✅ عرض الحقول في جدول المستخدمين الرئيسي
    list_display = (
        "username",
        "email",
        "full_name",
        "points_balance",
        "is_staff",
        "is_active",
        "is_blacklisted",
        "is_order_blocked",          # ✅ NEW
    )

    search_fields = ("username", "email", "full_name")

    list_filter = ("is_staff", "is_active", "is_blacklisted", "is_order_blocked")  # ✅ NEW

    # ✅ Actions
    actions = [block_users_orders, unblock_users_orders]


admin.site.register(User, CustomUserAdmin)
