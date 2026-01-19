from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.models import User
from orders.models import Cart, CartItem, DeliveryFee, Order
from products.models import Product, ProductVariant


import threading
from django.db import connection
from django.test import TransactionTestCase
from django.db import connections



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





class StockConcurrencyTests(TransactionTestCase):
    """
    Tests race conditions on stock using real DB locking.
    Runs ONLY on PostgreSQL.
    """
    reset_sequences = True

    def setUp(self):
        # Users
        self.user1 = User.objects.create_user(
            username="u1",
            email="u1@test.com",
            password="pass12345",
            full_name="User One"
        )
        self.user2 = User.objects.create_user(
            username="u2",
            email="u2@test.com",
            password="pass12345",
            full_name="User Two"
        )

        # Product + Variant
        self.product = Product.objects.create(
            name="Concurrent Product",
            description=""
        )
        self.variant = ProductVariant.objects.create(
            product=self.product,
            price=Decimal("100.00"),
            stock=5
        )

        # Delivery
        self.fee = DeliveryFee.objects.create(
            province_name="Sanaa",
            fee=Decimal("10.00")
        )

        # Carts
        cart1, _ = Cart.objects.get_or_create(user=self.user1)
        cart2, _ = Cart.objects.get_or_create(user=self.user2)

        self.item1 = CartItem.objects.create(
            cart=cart1,
            product_variant=self.variant,
            quantity=3
        )
        self.item2 = CartItem.objects.create(
            cart=cart2,
            product_variant=self.variant,
            quantity=3
        )


    def _place_order(self, email, item_id, results, index):
        client = self.client_class()
        client.login(email=email, password="pass12345")

        session = client.session
        session["checkout_items"] = str(item_id)
        session.save()

        response = client.post(
            reverse("orders:place_order"),
            data={
                "province": str(self.fee.id),
                "phone": "777777777",
                "city": "Sanaa",
                "address_details": "Street 1",
                "payment_method": "cod",
                "points_used": "0",
            }
        )
        results[index] = response.status_code

        connections.close_all()


    def test_concurrent_orders_on_same_stock(self):
        # 🔐 Only PostgreSQL supports reliable row-level locking
        if connection.vendor != "postgresql":
            self.skipTest("Concurrency test requires PostgreSQL")

        results = [None, None]

        t1 = threading.Thread(
            target=self._place_order,
            args=("u1@test.com", self.item1.id, results, 0)
        )
        t2 = threading.Thread(
            target=self._place_order,
            args=("u2@test.com", self.item2.id, results, 1)
        )

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        self.variant.refresh_from_db()

        # ✅ Only ONE order should succeed
        self.assertEqual(Order.objects.count(), 1)

        # ✅ Stock should never go negative
        self.assertEqual(self.variant.stock, 2)

        # One request must redirect (success)
        self.assertIn(302, results)