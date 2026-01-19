from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from orders.models import Cart, CartItem, Order, Payment, DeliveryFee
from products.models import Product, ProductVariant


class OrdersFlowTests(TestCase):
    def setUp(self):
        # user
        self.user = User.objects.create_user(
            username="u1",
            email="u1@test.com",
            password="pass12345"
        )

        # delivery fee
        self.df = DeliveryFee.objects.create(province_name="Cairo", fee=Decimal("20.00"))

        # product + variant
        self.product = Product.objects.create(name="P1")
        self.variant = ProductVariant.objects.create(
            product=self.product,
            stock=10,
            price=Decimal("100.00"),
        )

        # cart + item
        self.cart = Cart.objects.create(user=self.user)
        self.cart_item = CartItem.objects.create(cart=self.cart, product_variant=self.variant, quantity=2)

    def login(self):
        # ✅ أقوى من client.login (يتجاوز اختلاف USERNAME_FIELD)
        self.client.force_login(self.user)

    def _set_checkout_session(self, item_ids):
        session = self.client.session
        session["checkout_items"] = ",".join([str(i) for i in item_ids])
        session.save()

    def test_place_order_blocked_user_shows_blocked_page(self):
        """لو is_order_blocked=True لازم يمنع place_order ويرجع صفحة order_blocked"""
        self.login()
        self.user.is_order_blocked = True
        self.user.save(update_fields=["is_order_blocked"])

        self._set_checkout_session([self.cart_item.id])

        url = reverse("orders:place_order")
        resp = self.client.post(url, data={
            "province": self.df.id,
            "phone": "01000000000",
            "city": "Cairo",
            "address_details": "Street 1",
            "payment_method": "cod",
            "points_used": 0,
        })

        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, "orders/order_blocked.html")
        self.assertEqual(Order.objects.count(), 0)

    def test_place_order_creates_order_and_decrements_stock_and_clears_cart_item(self):
        """place_order يعمل Order + Payment ويخصم المخزون ويحذف عناصر السلة المحددة"""
        self.login()
        self._set_checkout_session([self.cart_item.id])

        url = reverse("orders:place_order")
        resp = self.client.post(url, data={
            "province": self.df.id,
            "phone": "01000000000",
            "city": "Cairo",
            "address_details": "Street 1",
            "payment_method": "cod",
            "points_used": 0,
        })

        self.assertEqual(resp.status_code, 302)  # redirect to order_detail
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Payment.objects.count(), 1)

        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 8)  # 10 - 2

        self.assertEqual(CartItem.objects.filter(id=self.cart_item.id).count(), 0)

    def test_cancel_order_restores_stock_and_sets_status_canceled(self):
        """cancel_order يرجع المخزون ويغير حالة الطلب إلى canceled"""
        self.login()
        self._set_checkout_session([self.cart_item.id])

        self.client.post(reverse("orders:place_order"), data={
            "province": self.df.id,
            "phone": "01000000000",
            "city": "Cairo",
            "address_details": "Street 1",
            "payment_method": "cod",
            "points_used": 0,
        })
        order = Order.objects.first()
        self.assertIsNotNone(order)  # ✅ تأكيد

        cancel_url = reverse("orders:cancel_order", args=[order.id])
        resp = self.client.post(cancel_url)
        self.assertEqual(resp.status_code, 302)

        order.refresh_from_db()
        self.assertEqual(order.status, "canceled")
        self.assertIsNotNone(order.canceled_at)

        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 10)

    def test_submit_refund_details_only_once(self):
        """Refund details لا يسمح بإرسالها مرتين"""
        self.login()

        order = Order.objects.create(
            user=self.user,
            phone_number="0100",
            city="Cairo",
            province="Cairo",
            address_details="x",
            total_price=Decimal("200.00"),
            total_points_used=0,
            status="canceled",
            delivery_fee=self.df,
            canceled_at=timezone.now(),
            canceled_by="customer",
        )
        payment = Payment.objects.create(
            order=order,
            user=self.user,
            amount=Decimal("200.00"),
            method="bank_transfer",
            status="verified",
            refund_status="pending",
            refund_amount=Decimal("190.00"),
            refund_fee=Decimal("10.00"),
            refund_requested_at=timezone.now(),
        )

        url = reverse("orders:submit_refund_details", args=[order.id])

        resp1 = self.client.post(url, data={
            "account_name": "A",
            "bank_name": "B",
            "account_number": "123",
        })
        self.assertEqual(resp1.status_code, 302)

        payment.refresh_from_db()
        self.assertTrue(payment.refund_details_submitted)
        self.assertIsNotNone(payment.refund_details_submitted_at)

        old_note = payment.refund_note
        resp2 = self.client.post(url, data={
            "account_name": "A2",
            "bank_name": "B2",
            "account_number": "999",
        })
        self.assertEqual(resp2.status_code, 302)

        payment.refresh_from_db()
        self.assertEqual(payment.refund_note, old_note)

    def test_bank_transfer_requires_payment_proof(self):
        """place_order لازم proof لو bank_transfer"""
        self.login()
        self._set_checkout_session([self.cart_item.id])

        url = reverse("orders:place_order")
        resp = self.client.post(url, data={
            "province": self.df.id,
            "phone": "01000000000",
            "city": "Cairo",
            "address_details": "Street 1",
            "payment_method": "bank_transfer",
            "points_used": 0,
        })

        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Please upload payment proof")

        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)
