from django.contrib.auth.models import AbstractUser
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
