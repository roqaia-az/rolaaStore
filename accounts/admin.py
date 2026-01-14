from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

class CustomUserAdmin(UserAdmin):
    model = User

    # عرض الحقول الإضافية في صفحة تعديل المستخدم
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
                "failed_cod_attempts",
            )
        }),
    )

    # عرض الحقول في جدول المستخدمين الرئيسي
    list_display = (
        "username",
        "email",
        "full_name",
        "points_balance",
        "is_staff",
        "is_active",
        "is_blacklisted",
    )

    # ممكن تضيفي حقول البحث أو التصفية حسب الحاجة
    search_fields = ("username", "email", "full_name")
    list_filter = ("is_staff", "is_active", "is_blacklisted")

admin.site.register(User, CustomUserAdmin)
