from django.db import models
from django.conf import settings
from orders.models import Order, Shipment
from products.models import ProductVariant, Material
from orders.models import Payment  # استورد Payment


User = settings.AUTH_USER_MODEL


class Notification(models.Model):
    NOTIFICATION_TYPE = [
        ("order", "Order"),
        ("shipment", "Shipment"),
        ("inventory", "Inventory"),
        ("system", "System"),
    ]

    TARGET_ROLE = [
        ("customer", "Customer"),
        ("admin", "Admin"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications"
    )
    # null = إشعار عام للإدارة

    title = models.CharField(max_length=255)
    message = models.TextField()

    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPE
    )

    target_role = models.CharField(
        max_length=20,
        choices=TARGET_ROLE
    )

    # علاقات اختيارية
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications"
    )

    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications"
    )

    product_variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications"
    )

    material = models.ForeignKey(
        Material,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications"
    )
    payment = models.ForeignKey(
    Payment,
    on_delete=models.CASCADE,
    null=True,
    blank=True,
    related_name="notifications"
    )


    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title
