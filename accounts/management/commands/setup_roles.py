from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

from orders.models import (
    Order,
    Payment,
    DeliveryFee,
    CartItem,
    WishlistItem,
)
from products.models import (
    Sale,
    ProductSale,
    Product,
    ProductVariant,
    Category,
)


class Command(BaseCommand):
    help = "Create dashboard roles (groups) and assign permissions"

    def handle(self, *args, **options):
        # -------------------
        # Helper: get permission by codename
        # -------------------
        def perm(model, codename: str):
            ct = ContentType.objects.get_for_model(model)
            return Permission.objects.get(content_type=ct, codename=codename)

        # -------------------
        # Create groups
        # -------------------
        groups = {
            "catalog_manager": Group.objects.get_or_create(name="catalog_manager")[0],
            "support": Group.objects.get_or_create(name="support")[0],
            "warehouse": Group.objects.get_or_create(name="warehouse")[0],
            "finance": Group.objects.get_or_create(name="finance")[0],
            "analyst": Group.objects.get_or_create(name="analyst")[0],
        }

        # Safe re-run: clear perms first
        for g in groups.values():
            g.permissions.clear()

        # -------------------
        # Base model perms: Orders/Payments
        # -------------------
        p_view_order = perm(Order, "view_order")
        p_change_order = perm(Order, "change_order")
        p_view_payment = perm(Payment, "view_payment")
        p_change_payment = perm(Payment, "change_payment")

        # Custom perms (Order/Payment)
        p_cancel_order = perm(Order, "can_cancel_order")
        p_ship_order = perm(Order, "can_ship_order")
        p_view_reports = perm(Order, "can_view_reports")
        p_export_reports = perm(Order, "can_export_reports")
        p_verify_payment = perm(Payment, "can_verify_payment")

        # -------------------
        # DeliveryFee model perms
        # -------------------
        p_view_deliveryfee = perm(DeliveryFee, "view_deliveryfee")
        p_add_deliveryfee = perm(DeliveryFee, "add_deliveryfee")
        p_change_deliveryfee = perm(DeliveryFee, "change_deliveryfee")
        p_delete_deliveryfee = perm(DeliveryFee, "delete_deliveryfee")

        # -------------------
        # Cart/Wishlist perms (Support)
        # -------------------
        p_delete_cartitem = perm(CartItem, "delete_cartitem")
        p_delete_wishlistitem = perm(WishlistItem, "delete_wishlistitem")

        # -------------------
        # Catalog/Product perms
        # -------------------
        p_view_product = perm(Product, "view_product")
        p_add_product = perm(Product, "add_product")
        p_change_product = perm(Product, "change_product")
        p_delete_product = perm(Product, "delete_product")

        p_view_variant = perm(ProductVariant, "view_productvariant")
        p_add_variant = perm(ProductVariant, "add_productvariant")
        p_change_variant = perm(ProductVariant, "change_productvariant")
        p_delete_variant = perm(ProductVariant, "delete_productvariant")

        p_view_category = perm(Category, "view_category")
        p_add_category = perm(Category, "add_category")
        p_change_category = perm(Category, "change_category")
        p_delete_category = perm(Category, "delete_category")

        # -------------------
        # Sales perms
        # -------------------
        p_view_sale = perm(Sale, "view_sale")
        p_add_sale = perm(Sale, "add_sale")
        p_change_sale = perm(Sale, "change_sale")
        p_delete_sale = perm(Sale, "delete_sale")

        p_view_productsale = perm(ProductSale, "view_productsale")
        p_add_productsale = perm(ProductSale, "add_productsale")
        p_change_productsale = perm(ProductSale, "change_productsale")
        p_delete_productsale = perm(ProductSale, "delete_productsale")

        # Custom perms (Sale/ProductSale) you added in Meta.permissions
        p_manage_sales = perm(Sale, "can_manage_sales")
        p_manage_product_sales = perm(ProductSale, "can_manage_product_sales")

        # -------------------
        # Assign perms by role
        # -------------------

        # 1) Catalog Manager: manage catalog + variants + stock + sales + delivery fees
        catalog = groups["catalog_manager"]
        catalog.permissions.add(
            # products
            p_view_product, p_add_product, p_change_product, p_delete_product,
            # variants (includes stock updates)
            p_view_variant, p_add_variant, p_change_variant, p_delete_variant,
            # categories
            p_view_category, p_add_category, p_change_category, p_delete_category,

            # sales
            p_view_sale, p_add_sale, p_change_sale, p_delete_sale,
            p_view_productsale, p_add_productsale, p_change_productsale, p_delete_productsale,
            p_manage_sales, p_manage_product_sales,

            # delivery fees
            p_view_deliveryfee, p_add_deliveryfee, p_change_deliveryfee, p_delete_deliveryfee,

            # optional: view orders/payments (read only)
            p_view_order, p_view_payment,
        )

        # 2) Support: view + change orders, can cancel, can update shipping, can help with cart/wishlist
        support = groups["support"]
        support.permissions.add(
            p_view_order, p_change_order,
            p_view_payment,  # read-only
            p_cancel_order,
            p_ship_order,
            p_delete_cartitem,
            p_delete_wishlistitem,
        )

        # 3) Warehouse: shipping only (no stock, no products)
        warehouse = groups["warehouse"]
        warehouse.permissions.add(
            p_view_order, p_change_order,
            p_ship_order,
        )

        # 4) Finance: manage payments verify/reject + reports/export
        finance = groups["finance"]
        finance.permissions.add(
            p_view_order,
            p_view_payment, p_change_payment,
            p_verify_payment,
            p_view_reports, p_export_reports,
        )

        # 5) Analyst: reports + export only
        analyst = groups["analyst"]
        analyst.permissions.add(
            p_view_reports, p_export_reports,
        )

        self.stdout.write(self.style.SUCCESS("✅ Roles created/updated successfully."))
        self.stdout.write("Groups: " + ", ".join(groups.keys()))
