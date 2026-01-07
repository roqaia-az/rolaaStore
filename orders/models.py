from django.db import models
from django.conf import settings
from products.models import ProductVariant
import uuid


User = settings.AUTH_USER_MODEL


# --------------------
# Delivery Fees
# --------------------
class DeliveryFee(models.Model):
    province_name = models.CharField(max_length=100)
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return self.province_name


# --------------------
# Shipment
# --------------------
class Shipment(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("on_the_way", "On the way"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    courier = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="shipments"
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    cost = models.DecimalField(max_digits=8, decimal_places=2)
    date = models.DateTimeField()

    def __str__(self):
        return f"Shipment {self.id}"


# --------------------
# Order
# --------------------
class Order(models.Model):
    PAYMENT_METHODS = [
        ("cod", "Cash on Delivery"),
        ("bank_transfer", "Bank Transfer"),
    ]

    PAYMENT_STATUS = [
        ("pending", "Pending"),
        ("verified", "Verified"),
        ("rejected", "Rejected"),
    ]

    ORDER_STATUS = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    customer = models.ForeignKey(User, on_delete=models.PROTECT)
    phone_number = models.CharField(max_length=20)

    city = models.CharField(max_length=100)
    province = models.CharField(max_length=100)
    address_details = models.TextField()

    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_points_used = models.PositiveIntegerField(default=0)

    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS)
    payment_proof = models.ImageField(upload_to="payment_proofs/", null=True, blank=True)

    status = models.CharField(max_length=20, choices=ORDER_STATUS)
    qr_token = models.UUIDField(default=uuid.uuid4, unique=True)

    delivery_fee = models.ForeignKey(DeliveryFee, on_delete=models.PROTECT)
    shipment = models.OneToOneField(Shipment, on_delete=models.SET_NULL, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.id}"


# --------------------
# Order Item
# --------------------
class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    product_variant = models.ForeignKey(ProductVariant, on_delete=models.PROTECT)

    name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    quantity = models.PositiveIntegerField()

    paid_with_points = models.BooleanField(default=False)
    points_cost = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.name


# --------------------
# Cart
# --------------------
class Cart(models.Model):
    customer = models.OneToOneField(User, on_delete=models.CASCADE)

    def __str__(self):
        return f"Cart for {self.customer}"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, related_name="items", on_delete=models.CASCADE)
    product_variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    paid_with_points = models.BooleanField(default=False)

    class Meta:
        unique_together = ("cart", "product_variant")


# --------------------
# Wishlist
# --------------------
class Wishlist(models.Model):
    customer = models.OneToOneField(User, on_delete=models.CASCADE)


class WishlistItem(models.Model):
    wishlist = models.ForeignKey(Wishlist, related_name="items", on_delete=models.CASCADE)
    product_variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE)

    class Meta:
        unique_together = ("wishlist", "product_variant")


# --------------------
# Payment
# --------------------
class Payment(models.Model):
    PAYMENT_METHODS = [
        ("cod", "Cash on Delivery"),
        ("bank_transfer", "Bank Transfer"),
        ("online", "Online Payment"),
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
        on_delete=models.PROTECT
    )

    customer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="payments"
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHODS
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
        return f"Payment for Order #{self.order.id}"
