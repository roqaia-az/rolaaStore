from django.db import models
from django.conf import settings
from orders.models import Order, Shipment
from products.models import ProductVariant, Material
from orders.models import Payment  # استورد Payment
from django.urls import reverse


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


    # ✅ هذا هو الجديد
    def get_admin_url(self):
        if self.order:
            return reverse("admin:orders_order_change", args=[self.order.id])

        if self.payment:
            return reverse("admin:orders_payment_change", args=[self.payment.id])

        if self.product_variant:
            return reverse(
                "admin:products_productvariant_change",
                args=[self.product_variant.id]
            )

        if self.shipment:
            return reverse(
                "admin:orders_shipment_change",
                args=[self.shipment.id]
            )

        return "#"
    
    @property
    def get_dashboard_url(self):
        """
        Returns the direct dashboard URL based on notification type.
        """
        if self.notification_type == "low_stock":
            return "/dashboard/inventory/"
        elif self.notification_type == "new_order":
            return "/dashboard/orders/"
        elif self.notification_type == "payment_received":
            return "/dashboard/payments/"
        else:
            return "/dashboard/notifications/"
