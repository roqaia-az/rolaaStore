from django.db import models
from django.conf import settings
from products.models import ProductVariant
import uuid

User = settings.AUTH_USER_MODEL


# --------------------
# Delivery Fee
# --------------------
class DeliveryFee(models.Model):
    province_name = models.CharField(max_length=100)
    fee = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    def __str__(self):
        return self.province_name


# --------------------
# Order
# --------------------
class Order(models.Model):

    ORDER_STATUS = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("processing", "Processing"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("canceled", "Canceled"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="orders",
        null=True,
        blank=True
    )

    phone_number = models.CharField(max_length=20, default="")

    city = models.CharField(max_length=100, default="")
    province = models.CharField(max_length=100, default="")
    address_details = models.TextField(default="")

    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_points_used = models.PositiveIntegerField(default=0)

    status = models.CharField(
        max_length=20,
        choices=ORDER_STATUS,
        default="pending"
    )

    delivery_fee = models.ForeignKey(
        DeliveryFee,
        on_delete=models.PROTECT,
        null=True,
        blank=True
    )

    qr_token = models.UUIDField(default=uuid.uuid4, unique=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.id}"


# --------------------
# Order Item
# --------------------
class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        related_name="items",
        on_delete=models.CASCADE
    )

    product_variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.PROTECT
    )

    name = models.CharField(max_length=255, default="")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    quantity = models.PositiveIntegerField(default=1)

    paid_with_points = models.BooleanField(default=False)
    points_cost = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.name


# --------------------
# Shipment
# --------------------
class Shipment(models.Model):

    SHIPMENT_STATUS = [
        ("pending", "Pending"),
        ("on_the_way", "On the way"),
        ("delivered", "Delivered"),
        ("canceled", "Canceled"),
    ]

    order = models.OneToOneField(
        Order,
        related_name="shipment",
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    courier = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="shipments"
    )

    status = models.CharField(
        max_length=20,
        choices=SHIPMENT_STATUS,
        default="pending"
    )

    cost = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Shipment for Order #{self.order_id}"


# --------------------
# Payment
# --------------------
class Payment(models.Model):

    PAYMENT_METHODS = [
        ("cod", "Cash on Delivery"),
        ("bank_transfer", "Bank Transfer"),
        ("online", "Online"),
    ]

    PAYMENT_STATUS = [
        ("pending", "Pending"),
        ("verified", "Verified"),
        ("rejected", "Rejected"),
        ("refunded", "Refunded"),
    ]

    order = models.OneToOneField(
        Order,
        related_name="payment",
        on_delete=models.PROTECT,
        null=True,
        blank=True
    )

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="payments",
        null=True,
        blank=True
    )

    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHODS,
        default="cod"
    )

    status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS,
        default="pending"
    )

    payment_proof = models.ImageField(
        upload_to="payment_proofs/",
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payment for Order #{self.order_id}"


# --------------------
# Cart
# --------------------
class Cart(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    def __str__(self):
        return f"Cart for {self.user}"


class CartItem(models.Model):
    cart = models.ForeignKey(
        Cart,
        related_name="items",
        on_delete=models.CASCADE
    )

    product_variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE
    )

    quantity = models.PositiveIntegerField(default=1)
    paid_with_points = models.BooleanField(default=False)

    class Meta:
        unique_together = ("cart", "product_variant")


# --------------------
# Wishlist
# --------------------
class Wishlist(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )


class WishlistItem(models.Model):
    wishlist = models.ForeignKey(
        Wishlist,
        related_name="items",
        on_delete=models.CASCADE
    )

    product_variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE
    )

    class Meta:
        unique_together = ("wishlist", "product_variant")
