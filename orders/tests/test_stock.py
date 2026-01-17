from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.models import User
from orders.models import Cart, CartItem, DeliveryFee, Order
from products.models import Product, ProductVariant


class StockPlaceOrderTests(TestCase):
    def setUp(self):
        # User
        self.user = User.objects.create_user(
            username="u1",
            email="u1@example.com",
            password="pass12345",
            full_name="User One",
        )

        # Product + Variant
        self.product = Product.objects.create(name="Test Product", description="")
        self.variant = ProductVariant.objects.create(
            product=self.product,
            price=Decimal("100.00"),
            stock=5,
        )

        # Delivery fee
        self.fee = DeliveryFee.objects.create(province_name="Sanaa", fee=Decimal("10.00"))

        # Cart + item
        self.cart, _ = Cart.objects.get_or_create(user=self.user)
        self.item = CartItem.objects.create(cart=self.cart, product_variant=self.variant, quantity=3)

        # Login
        self.client.login(email="u1@example.com", password="pass12345")

        # Put checkout_items in session (place_order يعتمد عليها)
        session = self.client.session
        session["checkout_items"] = str(self.item.id)
        session.save()

    def test_place_order_decrements_stock(self):
        """Successful place_order should decrement variant stock."""
        url = reverse("orders:place_order")
        resp = self.client.post(url, data={
            "province": str(self.fee.id),
            "phone": "777777777",
            "city": "Sanaa",
            "address_details": "Street 1",
            "payment_method": "cod",
            "points_used": "0",
        })

        # Should redirect to order_detail
        self.assertEqual(resp.status_code, 302)

        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 2)

        self.assertEqual(Order.objects.filter(user=self.user).count(), 1)

    def test_place_order_rejects_when_not_enough_stock(self):
        """If requested qty > stock, should not create order and should not change stock."""
        # Make stock less than cart qty
        self.variant.stock = 2
        self.variant.save()

        url = reverse("orders:place_order")
        resp = self.client.post(url, data={
            "province": str(self.fee.id),
            "phone": "777777777",
            "city": "Sanaa",
            "address_details": "Street 1",
            "payment_method": "cod",
            "points_used": "0",
        })

        # Should render page with error_message (200)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Only", status_code=200)  # يعتمد على نص الرسالة اللي بنسويه

        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 2)  # unchanged
        self.assertEqual(Order.objects.filter(user=self.user).count(), 0)
