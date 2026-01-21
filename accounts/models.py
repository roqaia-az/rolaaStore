from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.db import models


class User(AbstractUser):
    full_name = models.CharField(max_length=100)

    # نخزن آخر عنوان للـ Auto-fill وقت الطلب
    last_address_city = models.CharField(max_length=100, blank=True, null=True)
    last_address_street = models.CharField(max_length=255, blank=True, null=True)
    last_address_house_number = models.CharField(max_length=255, blank=True, null=True)

    # آخر رقم هاتف استخدمه في الطلب
    last_phone_number = models.CharField(max_length=20, blank=True, null=True)

    # نقاط المستخدم (تحسب من اللايكات)
    points_balance = models.IntegerField(default=0)

    is_blacklisted = models.BooleanField(default=False)
    # 🔒 Admin-only hard block (manual)
    is_order_blocked = models.BooleanField(
        default=False,
        help_text="If true, user is completely blocked from placing orders (admin decision)."
    )
    failed_cod_attempts = models.PositiveIntegerField(default=0)


    # تاريخ التسجيل
    # هذا موجود أصلاً في AbstractUser 👇
    # date_joined = models.DateTimeField(auto_now_add=True)

    # نخلي الـ username = email (اختياري لكن الأفضل)
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name', 'username']

    email = models.EmailField(unique=True)

    def __str__(self):
        return self.full_name


class UserFlagLog(models.Model):
    ACTIONS = [
        ("blacklist_on", "Blacklisted"),
        ("blacklist_off", "Unblacklisted"),
        ("order_block_on", "Order Blocked"),
        ("order_block_off", "Order Unblocked"),
        ("points_change", "Points Changed"),
        ("staff_change", "Staff Changed"),
        ("superuser_change", "Superuser Changed"),
        ("active_change", "Active Changed"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="flag_logs")
    action = models.CharField(max_length=30, choices=ACTIONS)
    reason = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_flag_logs")
    created_at = models.DateTimeField(auto_now_add=True)

    old_value = models.CharField(max_length=255, blank=True, default="")
    new_value = models.CharField(max_length=255, blank=True, default="")

    def __str__(self):
        return f"{self.user_id} {self.action} @ {self.created_at}"
