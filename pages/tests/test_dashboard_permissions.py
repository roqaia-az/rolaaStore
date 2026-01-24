from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType

from orders.models import Order, Payment
from products.models import ProductVariant, Product
from pages.dashboard_forms import UserCreateForm  # ضيفي هذا import فوق


User = get_user_model()


def add_perm(user, model, codename: str):
    ct = ContentType.objects.get_for_model(model)
    p = Permission.objects.get(content_type=ct, codename=codename)
    user.user_permissions.add(p)


class DashboardPermissionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Users
        cls.admin = User.objects.create_user(username="admin", email="admin@test.com", password="pass", is_staff=True, is_superuser=True)
        cls.staff = User.objects.create_user(username="staff", email="staff@test.com", password="pass", is_staff=True, is_superuser=False)
        cls.customer = User.objects.create_user(username="cust", email="cust@test.com", password="pass", is_staff=False)

        # Minimal data for some endpoints
        cls.order = Order.objects.create(
            user=cls.customer,
            status="pending",
            total_price=0,
            phone_number="777",
            city="Sanaa",
            province="Sanaa",
            address_details="X",
        )

    def test_dashboard_requires_staff(self):
        """Non-staff should be blocked from dashboard pages."""
        self.client.force_login(self.customer)
        resp = self.client.get(reverse("dashboard_users"))
        # staff_member_required -> redirect to admin login or 302
        self.assertIn(resp.status_code, (302, 403))

    def test_reports_data_requires_can_view_reports(self):
        """Staff without can_view_reports should be forbidden (403)."""
        self.client.force_login(self.staff)
        resp = self.client.get(reverse("dashboard_reports_data"))
        self.assertEqual(resp.status_code, 403)

        add_perm(self.staff, Order, "can_view_reports")
        resp = self.client.get(reverse("dashboard_reports_data"))
        self.assertEqual(resp.status_code, 200)

    def test_reports_export_requires_can_export_reports(self):
        self.client.force_login(self.staff)
        resp = self.client.get(reverse("dashboard_reports_export_csv"))
        self.assertEqual(resp.status_code, 403)

        add_perm(self.staff, Order, "can_export_reports")
        # export endpoint internally calls payload, but permission gate is can_export_reports
        resp = self.client.get(reverse("dashboard_reports_export_csv"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "text/csv")

    def test_order_update_status_cancel_requires_can_cancel_order(self):
        """Cancel path needs orders.can_cancel_order in addition to change_order."""
        self.client.force_login(self.staff)
        add_perm(self.staff, Order, "change_order")

        resp = self.client.post(reverse("dashboard_order_update_status", args=[self.order.id]), {"status": "canceled"})
        # view uses messages + redirect when forbidden, so expect redirect (302)
        self.assertEqual(resp.status_code, 302)

        add_perm(self.staff, Order, "can_cancel_order")
        resp = self.client.post(reverse("dashboard_order_update_status", args=[self.order.id]), {"status": "canceled"})
        self.assertEqual(resp.status_code, 302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "canceled")

    def test_order_update_status_shipping_requires_can_ship_order(self):
        """Shipping statuses need orders.can_ship_order."""
        # reset order
        self.order.status = "pending"
        self.order.save(update_fields=["status"])

        self.client.force_login(self.staff)
        add_perm(self.staff, Order, "change_order")

        resp = self.client.post(reverse("dashboard_order_update_status", args=[self.order.id]), {"status": "shipped"})
        self.assertEqual(resp.status_code, 302)
        self.order.refresh_from_db()
        self.assertNotEqual(self.order.status, "shipped")

        add_perm(self.staff, Order, "can_ship_order")
        resp = self.client.post(reverse("dashboard_order_update_status", args=[self.order.id]), {"status": "shipped"})
        self.assertEqual(resp.status_code, 302)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "shipped")

    def test_variant_stock_update_requires_change_productvariant(self):
        """Stock update endpoint requires products.change_productvariant."""
        # create minimal product/variant (use required fields الموجودة عندك)
        product = Product.objects.create(name="P", description="")
        variant = ProductVariant.objects.create(product=product, price=1, stock=5)

        self.client.force_login(self.staff)
        resp = self.client.post(reverse("dashboard_variant_stock_update", args=[variant.id]), {"stock": "9"})
        self.assertEqual(resp.status_code, 403)

        add_perm(self.staff, ProductVariant, "change_productvariant")
        resp = self.client.post(reverse("dashboard_variant_stock_update", args=[variant.id]), {"stock": "9"})
        self.assertEqual(resp.status_code, 302)
        variant.refresh_from_db()
        self.assertEqual(variant.stock, 9)


    def test_user_create_staff_requires_superuser(self):
        """
        Ensure:
        - Non-superuser cannot create staff user
        - Superuser can create staff user
        Use the real UserCreateForm required fields to avoid failing validation.
        """
        create_url = reverse("dashboard_user_create")

        # Build a valid payload based on required fields of the form
        form = UserCreateForm()
        payload = {}
        for name, field in form.fields.items():
            if name in ("groups", "user_permissions"):
                continue  # optional
            if name == "password":
                payload[name] = "pass12345"
                continue

            # required fields: fill with something reasonable
            if field.required:
                if name in ("is_active", "is_staff", "is_superuser"):
                    # we'll set these explicitly later
                    continue
                # booleans
                if field.__class__.__name__ in ("BooleanField", "NullBooleanField"):
                    payload[name] = "on"
                else:
                    payload[name] = "x"

        # Always set minimal identity fields if they exist
        payload["username"] = "newstaff2"
        if "email" in form.fields:
            payload["email"] = "newstaff2@test.com"
        payload["password"] = "pass12345"
        payload["is_active"] = "on"
        payload["is_staff"] = "on"

        # Fix required integer fields in your UserCreateForm
        if "points_balance" in form.fields:
            payload["points_balance"] = "0"
        if "failed_cod_attempts" in form.fields:
            payload["failed_cod_attempts"] = "0"

        # 1) staff (non-superuser) should NOT be able to create staff users
        self.client.force_login(self.staff)
        add_perm(self.staff, User, "add_user")

        resp = self.client.post(create_url, payload, follow=True)
        if resp.status_code == 200:
            form2 = resp.context["form"]
            print("FORM ERRORS:", form2.errors)

        self.assertFalse(User.objects.filter(username="newstaff2").exists())

        # 2) superuser should be able to create staff users
        payload["username"] = "newstaff3"
        if "email" in form.fields:
            payload["email"] = "newstaff3@test.com"

        
        self.client.force_login(self.admin)
        resp = self.client.post(create_url, payload)
        # if valid -> redirect
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(User.objects.filter(username="newstaff3").exists())
