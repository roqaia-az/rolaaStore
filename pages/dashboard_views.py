from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.contrib.auth.decorators import permission_required

from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.db.models import Sum, Count, F
from django.db.models.functions import TruncDate
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models import Sum, Count, Q, F, DecimalField, ExpressionWrapper
import csv
import io
from datetime import date
from django.http import HttpResponse
from django.contrib.auth.decorators import user_passes_test


from django.http import HttpResponseForbidden
from django.http import HttpResponseBadRequest
from django.http import JsonResponse

from accounts.models import User
from accounts.models import UserFlagLog
from orders.models import Order, OrderItem, DeliveryFee
from orders.models import Cart, CartItem, Wishlist, WishlistItem, Payment
from products.models import ProductVariant, Review
from notifications.models import Notification
from .dashboard_forms import (
    UserCreateForm, UserUpdateForm, UserFlagLogForm,
    OrderUpdateForm, StockUpdateForm, DeliveryFeeForm,
    ProductCreateForm, VariantCreateForm, ProductEditForm, VariantEditForm
)
from .dashboard_forms import PaymentVerifyRejectForm, RefundAdminForm

from products.models import ProductImage, Category, Size, Scent, Product
from .dashboard_forms import ProductImageForm
from .dashboard_forms import CategoryForm, SizeForm, ScentForm

from products.models import Sale, ProductSale
from .dashboard_forms import SaleForm, AddVariantsToSaleForm
from django.db.models.functions import TruncMonth, TruncWeek, ExtractQuarter


def _last_days_series(qs, days: int = 7, date_field: str = "created_at"):
    """Return list of (date, count) for last N days (including today)."""
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)

    data = (
        qs.filter(**{f"{date_field}__date__gte": start, f"{date_field}__date__lte": today})
        .annotate(d=TruncDate(date_field))
        .values("d")
        .annotate(c=Count("id"))
        .order_by("d")
    )
    by_date = {row["d"]: row["c"] for row in data}

    series = []
    for i in range(days):
        d = start + timedelta(days=i)
        series.append((d, int(by_date.get(d, 0))))
    return series


@staff_member_required
def dashboard_home(request):
    # --- KPIs ---
    total_users = User.objects.count()
    total_orders = Order.objects.count()
    pending_orders = Order.objects.filter(status="pending").count()
    shipped_orders = Order.objects.filter(status="shipped").count()
    delivered_orders = Order.objects.filter(status="delivered").count()
    canceled_orders = Order.objects.filter(status="canceled").count()

    # Revenue (exclude canceled)
    revenue = (
        Order.objects.exclude(status="canceled")
        .aggregate(s=Sum("total_price"))["s"]
        or Decimal("0.00")
    )

    # Inventory
    low_stock = ProductVariant.objects.filter(stock__lte=5).order_by("stock")[:10]
    variants_count = ProductVariant.objects.count()

    # Reviews
    reviews_count = Review.objects.count()
    recent_reviews = Review.objects.select_related("product", "customer").order_by("-created_at")[:8]

    # Notifications
    unread_admin_notifications = Notification.objects.filter(target_role="admin", is_read=False).count()
    recent_admin_notifications = Notification.objects.filter(target_role="admin").order_by("-created_at")[:8]

    # Trends: last 7 days orders and revenue
    last7_orders_series = _last_days_series(Order.objects.all(), days=7, date_field="created_at")
    # Revenue per day (approx: sum of total_price per date, exclude canceled)
    today = timezone.localdate()
    start = today - timedelta(days=6)
    rev_rows = (
        Order.objects.exclude(status="canceled")
        .filter(created_at__date__gte=start, created_at__date__lte=today)
        .annotate(d=TruncDate("created_at"))
        .values("d")
        .annotate(s=Sum("total_price"))
        .order_by("d")
    )
    rev_by_date = {r["d"]: (r["s"] or Decimal("0.00")) for r in rev_rows}
    last7_revenue_series = []
    for d, _ in last7_orders_series:
        last7_revenue_series.append((d, float(rev_by_date.get(d, Decimal("0.00")))))

    # Top products by quantity (last 30 days)
    top_items = (
        OrderItem.objects.filter(order__created_at__gte=timezone.now() - timedelta(days=30))
        .exclude(order__status="canceled")
        .values(item_name=F("name"))  # كان name=F("name") وسبب تعارض
        .annotate(
            qty=Sum("quantity"),
            revenue=Sum(F("price") * F("quantity")),
        )
        .order_by("-qty")[:8]
    )


    context = {
        "kpis": {
            "total_users": total_users,
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "shipped_orders": shipped_orders,
            "delivered_orders": delivered_orders,
            "canceled_orders": canceled_orders,
            "revenue": revenue,
            "variants_count": variants_count,
            "reviews_count": reviews_count,
            "unread_admin_notifications": unread_admin_notifications,
        },
        "low_stock": low_stock,
        "recent_reviews": recent_reviews,
        "recent_admin_notifications": recent_admin_notifications,
        "last7_orders_series": last7_orders_series,
        "last7_revenue_series": last7_revenue_series,
        "top_items": top_items,
    }
    return render(request, "dashboard/home.html", context)


@staff_member_required
def dashboard_orders(request):
    date_from = request.GET.get("from", "").strip()
    date_to   = request.GET.get("to", "").strip()

    status = request.GET.get("status", "").strip()
    q = request.GET.get("q", "").strip()

    pay_method = request.GET.get("pay_method", "").strip()          # NEW
    pay_status = request.GET.get("pay_status", "").strip()          # NEW
    refund_status = request.GET.get("refund_status", "").strip()    # NEW

    qs = Order.objects.select_related("user").order_by("-created_at")

    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)


    # Order status filter
    if status:
        qs = qs.filter(status=status)

    # Payment filters (assumes related_name="payment")
    # لو ما فيه payment لبعض الطلبات، هذه الفلاتر بتجيب فقط اللي عندها payment (طبيعي)
    if pay_method:
        qs = qs.filter(payment__method=pay_method)

    if pay_status:
        qs = qs.filter(payment__status=pay_status)

    if refund_status:
        qs = qs.filter(payment__refund_status=refund_status)

    # Search (مهم: لازم يكون داخل Q() مع اقواس)
    if q:
        qs = qs.filter(
            Q(phone_number__icontains=q)
            | Q(city__icontains=q)
            | Q(province__icontains=q)
        )

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    orders_on_page = list(page_obj.object_list.select_related("delivery_fee").prefetch_related("items"))
    for o in orders_on_page:
        items_subtotal = Decimal("0.00")
        for it in o.items.all():
            items_subtotal += (it.price * it.quantity)

        delivery_amount = o.delivery_fee.fee if o.delivery_fee else Decimal("0.00")
        total_before_discount = items_subtotal + delivery_amount
        discount_amount = total_before_discount - (o.total_price or Decimal("0.00"))
        if discount_amount < 0:
            discount_amount = Decimal("0.00")

        # attach dynamic attrs for template
        o.items_subtotal = items_subtotal
        o.delivery_amount = delivery_amount
        o.discount_amount = discount_amount


    page_obj.object_list = orders_on_page

    context = {
        "page_obj": page_obj,
        "status": status,
        "q": q,

        # NEW: pass selected values back to template
        "pay_method": pay_method,
        "pay_status": pay_status,
        "refund_status": refund_status,

        "status_choices": Order.ORDER_STATUS,
    }
    return render(request, "dashboard/orders.html", context)



@staff_member_required
@permission_required("products.view_productvariant", raise_exception=True)
def dashboard_inventory(request):
    q = request.GET.get("q", "").strip()
    only_low = request.GET.get("low", "1").strip()  # default low stock

    qs = ProductVariant.objects.select_related("product", "size", "scent").order_by("stock", "product__name")
    if q:
        qs = qs.filter(product__name__icontains=q)
    if only_low == "1":
        qs = qs.filter(stock__lte=10)

    paginator = Paginator(qs, 30)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {"page_obj": page_obj, "q": q, "only_low": only_low}
    return render(request, "dashboard/inventory.html", context)


@staff_member_required
@permission_required("products.change_product", raise_exception=True)
def dashboard_product_images(request, product_id: int):
    product = get_object_or_404(Product, id=product_id)
    images = product.images.all().order_by("order_index", "-created_at")

    if request.method == "POST":
        form = ProductImageForm(request.POST, request.FILES)
        if form.is_valid():
            img = form.save(commit=False)
            img.product = product
            img.save()
            messages.success(request, "Image uploaded.")
            return redirect("dashboard_product_images", product_id=product.id)
    else:
        form = ProductImageForm()

    return render(request, "dashboard/product_images.html", {
        "product": product,
        "images": images,
        "form": form,
    })


@require_POST
@staff_member_required
@permission_required("products.change_product", raise_exception=True)
def dashboard_product_image_delete(request, image_id: int):
    img = get_object_or_404(ProductImage, id=image_id)
    pid = img.product_id
    img.delete()
    messages.success(request, "Image deleted.")
    return redirect("dashboard_product_images", product_id=pid)



@staff_member_required
@permission_required("products.view_product", raise_exception=True)
def dashboard_ajax_product_images(request):
    product_id = request.GET.get("product_id")
    if not product_id:
        return JsonResponse({"images": []})

    qs = ProductImage.objects.filter(product_id=product_id).order_by("order_index", "-created_at")
    return JsonResponse({
        "images": [{"id": img.id, "label": f"#{img.id} - {img.alt_text or 'Image'}"} for img in qs]
    })




@require_POST
@staff_member_required
@permission_required("products.change_productvariant", raise_exception=True)
def dashboard_variant_stock_update(request, variant_id: int):
    variant = get_object_or_404(ProductVariant, id=variant_id)

    try:
        stock = int(request.POST.get("stock", "").strip())
    except (TypeError, ValueError):
        messages.error(request, "Invalid stock value.")
        return redirect(request.META.get("HTTP_REFERER", "dashboard_inventory"))

    if stock < 0:
        messages.error(request, "Stock cannot be negative.")
        return redirect(request.META.get("HTTP_REFERER", "dashboard_inventory"))

    variant.stock = stock
    variant.save(update_fields=["stock"])
    messages.success(request, "Stock updated.")
    if variant.stock <= 5:
        Notification.objects.get_or_create(
            target_role="admin",
            notification_type="low_stock",
            product_variant=variant,
            defaults={
                "title": f"Stock low: {variant.product.name} ({variant.sku})",
                "message": f"Only {variant.stock} left in stock.",
            }
        )
    return redirect(request.META.get("HTTP_REFERER", "dashboard_inventory"))





def notify_order_cancelled(order_id):
    order = get_object_or_404(Order, id=order_id)

    customer_name = getattr(order.customer, 'full_name', order.customer.username if order.customer else "Unknown Customer")

    Notification.objects.get_or_create(
        target_role="admin",  # "admin" للإشعارات للوحة الإدارة
        notification_type="order_cancelled",
        order=order,
        title=f"Order Cancelled: #{order.id}",
        message=f"The order #{order.id} for {customer_name} has been cancelled.",
    )



@staff_member_required
@permission_required("products.add_product", raise_exception=True)
def dashboard_product_create(request):
    if request.method == "POST":
        form = ProductCreateForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save()

            # ✅ Save uploaded images (if any)
            files = request.FILES.getlist("images")
            if files:
                # نرتب الصور بالترتيب اللي انرفعت فيه
                start_index = ProductImage.objects.filter(product=product).count()
                for i, f in enumerate(files, start=start_index):
                    ProductImage.objects.create(
                        product=product,
                        image=f,
                        order_index=i,
                        alt_text=product.name
                    )

            messages.success(request, "Product created. Now add images.")
            # ✅ روح مباشرة لإضافة variant والمنتج محدد
            return redirect("dashboard_product_images", product_id=product.id)
    else:
        form = ProductCreateForm()

    return render(request, "dashboard/product_form.html", {"form": form})



@staff_member_required
@permission_required("products.add_productvariant", raise_exception=True)
def dashboard_variant_create(request):
    product_id = request.GET.get("product")  # من الرابط

    if request.method == "POST":
        # لو كان المنتج مقفل (disabled)، لازم ناخذه من GET أو hidden input
        pid = request.POST.get("product") or product_id
        form = VariantCreateForm(request.POST, request.FILES, product_id=pid)
        if form.is_valid():
            v = form.save()
            messages.success(request, "Variant created.")
            return redirect(f"{reverse('dashboard_variant_create')}?product={v.product_id}")
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        initial = {}
        if product_id:
            initial["product"] = product_id
        form = VariantCreateForm(initial=initial, product_id=product_id)

        # اختياري: إذا جاء product من add product نخليه مقفل
        if product_id and "product" in form.fields:
            form.fields["product"].disabled = True

    return render(request, "dashboard/variant_form.html", {"form": form, "product_id": product_id})




@staff_member_required
def dashboard_reviews(request):
    qs = Review.objects.select_related("product", "customer").order_by("-created_at")
    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {"page_obj": page_obj}
    return render(request, "dashboard/reviews.html", context)


@staff_member_required
def dashboard_notifications(request):
    qs = Notification.objects.filter(target_role="admin").order_by("-created_at")
    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {"page_obj": page_obj}
    return render(request, "dashboard/notifications.html", context)


@require_POST
@staff_member_required
def dashboard_notification_mark_read(request, notif_id: int):
    notif = get_object_or_404(Notification, id=notif_id, target_role="admin")
    notif.is_read = True
    notif.save(update_fields=["is_read"])
    return redirect(request.META.get("HTTP_REFERER", "dashboard_notifications"))



@staff_member_required
def dashboard_order_detail(request, order_id: int):
    order = get_object_or_404(
        Order.objects.select_related("user", "delivery_fee").prefetch_related("items"),
        id=order_id,
    )

    items = list(order.items.all())

    items_subtotal = Decimal("0.00")
    for it in items:
        items_subtotal += (it.price * it.quantity)

    delivery_amount = Decimal("0.00")
    if order.delivery_fee:
        delivery_amount = order.delivery_fee.fee

    total_before_discount = items_subtotal + delivery_amount
    discount_amount = total_before_discount - (order.total_price or Decimal("0.00"))
    if discount_amount < 0:
        discount_amount = Decimal("0.00")

    context = {
        "order": order,
        "items": items,
        "status_choices": Order.ORDER_STATUS,
        "form": OrderUpdateForm(instance=order),
        "is_final": (order.status in ("delivered", "canceled")),
        # NEW breakdown:
        "items_subtotal": items_subtotal,
        "delivery_amount": delivery_amount,
        "discount_amount": discount_amount,
        "total_before_discount": total_before_discount,
    }
    return render(request, "dashboard/order_detail.html", context)




@require_POST
@staff_member_required
@permission_required("orders.change_order", raise_exception=True)
def dashboard_order_update(request, order_id: int):
    order = get_object_or_404(Order, id=order_id)
    form = OrderUpdateForm(request.POST, instance=order)
    if form.is_valid():
        form.save()
        messages.success(request, "Order updated.")
    else:
        messages.error(request, "Invalid data.")
    return redirect("dashboard_order_detail", order_id=order.id)



@require_POST
@staff_member_required
@permission_required("orders.change_order", raise_exception=True)
def dashboard_order_update_status(request, order_id: int):
    order = get_object_or_404(Order, id=order_id)
    new_status = (request.POST.get("status") or "").strip()

    valid_statuses = {s for s, _ in Order.ORDER_STATUS}
    if new_status not in valid_statuses:
        messages.error(request, "Invalid status.")
        return redirect("dashboard_order_detail", order_id=order.id)

    # ✅ FINAL = لا تعديل
    if order.status in ("delivered", "canceled"):
        messages.error(request, "This order is final (Delivered/Canceled) and cannot be modified.")
        return redirect("dashboard_order_detail", order_id=order.id)

     # 🔒 Cancel يحتاج permission إضافي (Support/Admin فقط)
    if new_status == "canceled" and not request.user.has_perm("orders.can_cancel_order"):
        messages.error(request, "You don't have permission to cancel orders.")
        return redirect("dashboard_order_detail", order_id=order.id)

    # 🔒 Shipping statuses تحتاج permission إضافي (Support + Warehouse)
    shipping_statuses = {"processing", "shipped", "delivered"}
    if new_status in shipping_statuses and not request.user.has_perm("orders.can_ship_order"):
        messages.error(request, "You don't have permission to update shipping status.")
        return redirect("dashboard_order_detail", order_id=order.id)
    
    # ✅ منع الرجوع للخلف (مع السماح بـ canceled)
    status_rank = {"pending": 10, "confirmed": 20, "processing": 30, "shipped": 40, "delivered": 50}
    if new_status != "canceled":
        if new_status in status_rank and order.status in status_rank:
            if status_rank[new_status] < status_rank[order.status]:
                messages.error(request, "You cannot move the order status backwards.")
                return redirect("dashboard_order_detail", order_id=order.id)

    # ✅ bank transfer: verified قبل shipped/delivered
    p = getattr(order, "payment", None)
    if p and p.method == "bank_transfer" and new_status in ("shipped", "delivered"):
        if p.status != "verified":
            messages.error(request, "Bank transfer orders cannot be shipped/delivered until payment is verified.")
            return redirect("dashboard_order_detail", order_id=order.id)

    order.status = new_status
    order.save(update_fields=["status"])
    messages.success(request, f"Order status updated to {new_status}.")
    return redirect("dashboard_order_detail", order_id=order.id)


@staff_member_required
@permission_required("accounts.view_user", raise_exception=True)
def dashboard_users(request):
    q = (request.GET.get("q") or "").strip()

    qs = User.objects.all().order_by("-date_joined")
    if q:
        qs = qs.filter(
            Q(username__icontains=q)
            | Q(email__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
        )

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {"page_obj": page_obj, "q": q}
    return render(request, "dashboard/users.html", context)


@require_POST
@staff_member_required
@user_passes_test(lambda u: u.is_superuser)
def dashboard_user_toggle_active(request, user_id: int):
    u = get_object_or_404(User, id=user_id)

    # حماية بسيطة: لا تقفلي حسابك أنتِ بالغلط
    if u.id == request.user.id:
        messages.error(request, "You can't deactivate your own account.")
        return redirect("dashboard_users")

    u.is_active = not u.is_active
    u.save(update_fields=["is_active"])
    messages.success(request, f"User {'activated' if u.is_active else 'deactivated'}.")
    return redirect("dashboard_users")


@require_POST
@staff_member_required
@user_passes_test(lambda u: u.is_superuser)
def dashboard_user_toggle_staff(request, user_id: int):
    u = get_object_or_404(User, id=user_id)

    if u.id == request.user.id:
        messages.error(request, "You can't change your own staff flag here.")
        return redirect("dashboard_users")

    u.is_staff = not u.is_staff
    u.save(update_fields=["is_staff"])
    messages.success(request, f"User staff set to {u.is_staff}.")
    return redirect("dashboard_users")


@staff_member_required
@permission_required("accounts.add_user", raise_exception=True)
def dashboard_user_create(request):
    if request.method == "POST":
        form = UserCreateForm(request.POST)
        if form.is_valid():
            # حماية: فقط superuser يقدر ينشئ superuser
            if form.cleaned_data.get("is_superuser") and not request.user.is_superuser:
                return HttpResponseForbidden("Only superusers can create superusers.")
            if form.cleaned_data.get("is_staff") and not request.user.is_superuser:
                return HttpResponseForbidden("Only superusers can create staff users.")

            # 🔒 Only superuser can assign groups/permissions
            if (form.cleaned_data.get("groups") or form.cleaned_data.get("user_permissions")) and not request.user.is_superuser:
                return HttpResponseForbidden("Only superusers can assign roles/permissions.")

            u = form.save()
            messages.success(request, "User created.")
            return redirect("dashboard_user_edit", user_id=u.id)
    else:
        form = UserCreateForm()
    return render(request, "dashboard/user_form.html", {"form": form, "mode": "create"})


@staff_member_required
@permission_required("accounts.change_user", raise_exception=True)
def dashboard_user_edit(request, user_id: int):
    u = get_object_or_404(User, id=user_id)

    if request.method == "POST":
        form = UserUpdateForm(request.POST, instance=u)
        log_form = UserFlagLogForm(request.POST)

        if form.is_valid():
            # snapshot قبل التعديل لتسجيل logs
            old = User.objects.get(id=u.id)

            # حماية superuser
            if ("is_superuser" in form.changed_data) and not request.user.is_superuser:
                return HttpResponseForbidden("Only superusers can change superuser flag.")

            if ("is_staff" in form.changed_data) and not request.user.is_superuser:
                return HttpResponseForbidden("Only superusers can change staff flag.")

            # 🔒 Only superuser can change groups/permissions
            if (("groups" in form.changed_data) or ("user_permissions" in form.changed_data)) and not request.user.is_superuser:
                return HttpResponseForbidden("Only superusers can change roles/permissions.")

            form.save()

            # سجّل logs لبعض الحقول المهمة
            def log_if_changed(field, action_on=None, action_off=None):
                if field in form.changed_data:
                    oldv = getattr(old, field)
                    newv = getattr(u, field)
                    action = None
                    if isinstance(newv, bool) and action_on and action_off:
                        action = action_on if newv else action_off
                    else:
                        action = "points_change" if field == "points_balance" else "active_change"
                    UserFlagLog.objects.create(
                        user=u, action=action,
                        reason="",
                        created_by=request.user,
                        old_value=str(oldv), new_value=str(newv),
                    )

            log_if_changed("is_blacklisted", "blacklist_on", "blacklist_off")
            log_if_changed("is_order_blocked", "order_block_on", "order_block_off")
            log_if_changed("points_balance")
            log_if_changed("is_staff", "staff_change", "staff_change")
            if "is_superuser" in form.changed_data:
                UserFlagLog.objects.create(
                    user=u, action="superuser_change",
                    created_by=request.user,
                    old_value=str(old.is_superuser), new_value=str(u.is_superuser),
                )

            messages.success(request, "User updated.")
            return redirect("dashboard_user_edit", user_id=u.id)

        # إضافة log يدوي (سبب blacklist مثلاً)
        if log_form.is_valid() and (request.POST.get("add_log") == "1"):
            log = log_form.save(commit=False)
            log.user = u
            log.created_by = request.user
            log.save()
            messages.success(request, "Log added.")
            return redirect("dashboard_user_edit", user_id=u.id)
    else:
        form = UserUpdateForm(instance=u)
        log_form = UserFlagLogForm()

    # cancel history (أسباب الإلغاء حق المستخدم)
    canceled_orders = Order.objects.filter(user=u, status="canceled").order_by("-canceled_at")[:20]
    logs = UserFlagLog.objects.filter(user=u).order_by("-created_at")[:50]

    return render(request, "dashboard/user_edit.html", {
        "u": u,
        "form": form,
        "log_form": log_form,
        "logs": logs,
        "canceled_orders": canceled_orders,
    })


@require_POST
@staff_member_required
@user_passes_test(lambda u: u.is_superuser)
def dashboard_user_delete(request, user_id: int):
    u = get_object_or_404(User, id=user_id)
    if u.id == request.user.id:
        messages.error(request, "You can't delete your own account.")
        return redirect("dashboard_users")
    if u.is_superuser and not request.user.is_superuser:
        return HttpResponseForbidden("Only superusers can delete superusers.")
    u.delete()
    messages.success(request, "User deleted.")
    return redirect("dashboard_users")


'''
@staff_member_required
def dashboard_reports(request):
    period = (request.GET.get("period") or "30").strip()
    days = 30 if period not in {"7", "30"} else int(period)
    start_dt = timezone.now() - timedelta(days=days)

    orders_qs = Order.objects.filter(created_at__gte=start_dt).exclude(status="canceled")

    total_orders = orders_qs.count()
    revenue = orders_qs.aggregate(s=Sum("total_price"))["s"] or Decimal("0.00")

    # daily orders (chart)
    daily = (
        orders_qs.annotate(d=TruncDate("created_at"))
        .values("d")
        .annotate(c=Count("id"), s=Sum("total_price"))
        .order_by("d")
    )
    daily_series = [(row["d"], int(row["c"]), float(row["s"] or Decimal("0.00"))) for row in daily]

    # Top customers (by revenue)
    top_customers = (
        orders_qs.values("user_id", "user__username", "user__email")
        .annotate(
            orders=Count("id"),
            spent=Sum("total_price"),
        )
        .order_by("-spent")[:10]
    )

    context = {
        "period": str(days),
        "total_orders": total_orders,
        "revenue": revenue,
        "daily_series": daily_series,
        "top_customers": top_customers,
    }
    return render(request, "dashboard/reports.html", context)

'''

@staff_member_required
@permission_required("orders.can_view_reports", raise_exception=True)
def dashboard_reports(request):
    # نحاول نجيب الخيارات من choices لو موجودة
    order_status_choices = []
    payment_status_choices = []
    payment_method_choices = []

    try:
        order_status_choices = list(getattr(Order, "STATUS_CHOICES", []))
    except Exception:
        order_status_choices = []

    try:
        payment_status_choices = list(getattr(Payment, "STATUS_CHOICES", []))
    except Exception:
        payment_status_choices = []

    try:
        payment_method_choices = list(getattr(Payment, "METHOD_CHOICES", []))
    except Exception:
        payment_method_choices = []

    context = {
        # ✅ هذه هي الـ choices الصحيحة من موديلاتك
        "order_status_choices": Order.ORDER_STATUS,
        "payment_status_choices": Payment.PAYMENT_STATUS,
        "payment_method_choices": Payment.PAYMENT_METHODS,
    }
    return render(request, "dashboard/reports.html", context)


def _reports_payload_from_request(request):
    date_from = (request.GET.get("from") or "").strip()   # YYYY-MM-DD
    date_to   = (request.GET.get("to") or "").strip()
    order_status = (request.GET.get("order_status") or "").strip()
    pay_status   = (request.GET.get("pay_status") or "").strip()
    pay_method   = (request.GET.get("pay_method") or "").strip()
    group_by     = (request.GET.get("group_by") or "day").strip()  # day/week/month

    qs = Order.objects.select_related("user")

    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)


    if order_status:
        qs = qs.filter(status=order_status)

    if pay_status:
        qs = qs.filter(payment__status=pay_status)
    if pay_method:
        qs = qs.filter(payment__method=pay_method)

    # KPIs
    total_orders = qs.count()
    pending_orders = qs.filter(status="pending").count()
    verified_orders = qs.filter(payment__status="verified")
    verified_revenue = verified_orders.aggregate(s=Sum("total_price"))["s"] or Decimal("0.00")

    # breakdowns
    orders_breakdown = list(
        qs.values("status").annotate(c=Count("id")).order_by("status")
    )

    payments_breakdown = list(
        Payment.objects.filter(order__in=qs)
        .values("status")
        .annotate(c=Count("id"))
        .order_by("status")
    )

    # time series
    if group_by == "month":
        trunc = TruncMonth("created_at")
    elif group_by == "week":
        trunc = TruncWeek("created_at")
    else:
        trunc = TruncDate("created_at")

    series = (
        qs.annotate(t=trunc)
        .values("t")
        .annotate(
            orders=Count("id"),
            revenue=Sum("total_price"),
            verified_revenue=Sum("total_price", filter=Q(payment__status="verified")),
        )
        .order_by("t")
    )

    time_series = [{
        "t": row["t"].isoformat() if row["t"] else None,
        "orders": int(row["orders"] or 0),
        "revenue": float(row["revenue"] or 0),
        "verified_revenue": float(row["verified_revenue"] or 0),
    } for row in series]

    # quarterly verified revenue
    quarterly = (
        verified_orders
        .annotate(q=ExtractQuarter("created_at"))
        .values("q")
        .annotate(total=Sum("total_price"))
        .order_by("q")
    )
    quarterly_series = [{"q": int(r["q"]), "total": float(r["total"] or 0)} for r in quarterly]

    # top products
    revenue_expr = ExpressionWrapper(
        F("price") * F("quantity"),
        output_field=DecimalField(max_digits=12, decimal_places=2)
    )

    top_products_qs = (
        OrderItem.objects.filter(order__in=qs)
        .values("product_variant__product__name")
        .annotate(qty=Sum("quantity"), revenue=Sum(revenue_expr))
        .order_by("-revenue")[:10]
    )
    top_products = [{
        "name": r["product_variant__product__name"],
        "qty": int(r["qty"] or 0),
        "revenue": float(r["revenue"] or 0),
    } for r in top_products_qs]

    # top categories
    top_categories_qs = (
        OrderItem.objects.filter(order__in=qs)
        .values("product_variant__product__categories__name")
        .annotate(qty=Sum("quantity"), revenue=Sum(revenue_expr))
        .order_by("-revenue")[:10]
    )
    top_categories = [{
        "name": r["product_variant__product__categories__name"] or "Uncategorized",
        "qty": int(r["qty"] or 0),
        "revenue": float(r["revenue"] or 0),
    } for r in top_categories_qs]

    # top customers
    top_customers_qs = (
        qs.values("user__username", "user__email")
        .annotate(orders=Count("id"), spent=Sum("total_price"))
        .order_by("-spent")[:10]
    )
    top_customers = [{
        "username": r["user__username"],
        "email": r["user__email"],
        "orders": int(r["orders"] or 0),
        "spent": float(r["spent"] or 0),
    } for r in top_customers_qs]

    payload = {
        "filters": {
            "from": date_from,
            "to": date_to,
            "order_status": order_status,
            "pay_status": pay_status,
            "pay_method": pay_method,
            "group_by": group_by,
        },
        "kpis": {
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "verified_revenue": float(verified_revenue),
        },
        "orders_breakdown": orders_breakdown,
        "payments_breakdown": payments_breakdown,
        "time_series": time_series,
        "quarterly_series": quarterly_series,
        "top_products": top_products,
        "top_categories": top_categories,
        "top_customers": top_customers,
    }
    return payload



@staff_member_required
@permission_required("orders.can_view_reports", raise_exception=True)
def dashboard_reports_data(request):
    return JsonResponse(_reports_payload_from_request(request))



@staff_member_required
@permission_required("orders.can_export_reports", raise_exception=True)
def dashboard_reports_export_csv(request):
    data = _reports_payload_from_request(request)

    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = 'attachment; filename="reports.csv"'
    w = csv.writer(resp)

    # Summary
    w.writerow(["SECTION", "KEY", "VALUE"])
    w.writerow(["KPIS", "total_orders", data["kpis"]["total_orders"]])
    w.writerow(["KPIS", "pending_orders", data["kpis"]["pending_orders"]])
    w.writerow(["KPIS", "verified_revenue", data["kpis"]["verified_revenue"]])
    w.writerow([])

    # Quarterly
    w.writerow(["Quarter", "Verified Revenue"])
    for r in data["quarterly_series"]:
        w.writerow([f"Q{r['q']}", r["total"]])
    w.writerow([])

    # Orders breakdown
    w.writerow(["Order Status", "Count"])
    for r in data["orders_breakdown"]:
        w.writerow([r["status"], r["c"]])
    w.writerow([])

    # Payments breakdown
    w.writerow(["Payment Status", "Count"])
    for r in data["payments_breakdown"]:
        w.writerow([r["status"], r["c"]])
    w.writerow([])

    # Top products
    w.writerow(["Top Products", "Qty", "Revenue"])
    for r in data["top_products"]:
        w.writerow([r["name"], r["qty"], r["revenue"]])
    w.writerow([])

    # Top categories
    w.writerow(["Top Categories", "Qty", "Revenue"])
    for r in data["top_categories"]:
        w.writerow([r["name"], r["qty"], r["revenue"]])
    w.writerow([])

    # Top customers
    w.writerow(["Top Customers", "Orders", "Spent", "Email"])
    for r in data["top_customers"]:
        w.writerow([r["username"], r["orders"], r["spent"], r["email"]])

    return resp




@staff_member_required
@permission_required("orders.view_payment", raise_exception=True)
def dashboard_payments(request):
    method = (request.GET.get("method") or "").strip()
    status = (request.GET.get("status") or "").strip()
    refund_status = (request.GET.get("refund_status") or "").strip()
    q = (request.GET.get("q") or "").strip()

    qs = Payment.objects.select_related("order", "user").order_by("-created_at")

    if method:
        qs = qs.filter(method=method)
    if status:
        qs = qs.filter(status=status)
    if refund_status:
        qs = qs.filter(refund_status=refund_status)
    if q:
        qs = qs.filter(
            Q(id__icontains=q) |
            Q(order__id__icontains=q) |
            Q(user__email__icontains=q) |
            Q(user__username__icontains=q)
        )

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    payments_on_page = list(page_obj.object_list.select_related("order__delivery_fee").prefetch_related("order__items"))
    for p in payments_on_page:
        if not p.order:
            p.items_subtotal = Decimal("0.00")
            p.delivery_amount = Decimal("0.00")
            p.discount_amount = Decimal("0.00")
            continue

        items_subtotal = Decimal("0.00")
        for it in p.order.items.all():
            items_subtotal += (it.price * it.quantity)

        delivery_amount = p.order.delivery_fee.fee if p.order.delivery_fee else Decimal("0.00")
        total_before_discount = items_subtotal + delivery_amount
        discount_amount = total_before_discount - (p.order.total_price or Decimal("0.00"))
        if discount_amount < 0:
            discount_amount = Decimal("0.00")

        p.items_subtotal = items_subtotal
        p.delivery_amount = delivery_amount
        p.discount_amount = discount_amount

    page_obj.object_list = payments_on_page

    return render(request, "dashboard/payments.html", {
        "page_obj": page_obj,
        "method": method,
        "status": status,
        "refund_status": refund_status,
        "q": q,
    })



@staff_member_required
@permission_required("orders.view_payment", raise_exception=True)
def dashboard_payment_detail(request, payment_id: int):
    p = get_object_or_404(
        Payment.objects.select_related("order__delivery_fee", "user").prefetch_related("order__items"),
        id=payment_id
    )

    verify_form = PaymentVerifyRejectForm(instance=p)
    refund_form = RefundAdminForm(instance=p)

    # ===== Breakdown (مثل العميل) =====
    items_subtotal = Decimal("0.00")
    delivery_amount = Decimal("0.00")
    discount_amount = Decimal("0.00")
    total_before_discount = Decimal("0.00")

    if p.order:
        for it in p.order.items.all():
            items_subtotal += (it.price * it.quantity)

        if p.order.delivery_fee:
            delivery_amount = p.order.delivery_fee.fee

        total_before_discount = items_subtotal + delivery_amount
        order_total = p.order.total_price or Decimal("0.00")
        discount_amount = total_before_discount - order_total
        if discount_amount < 0:
            discount_amount = Decimal("0.00")

    can_edit_payment = (p.status == "pending")

    can_refund_actions = (
        (p.refund_status or "") == "pending"
        and p.method == "bank_transfer"
        and p.status == "verified"
        and p.order is not None
        and p.order.status == "canceled"
    )


    return render(request, "dashboard/payment_detail.html", {
        "p": p,
        "verify_form": verify_form,
        "refund_form": refund_form,

        # NEW breakdown context
        "items_subtotal": items_subtotal,
        "delivery_amount": delivery_amount,
        "discount_amount": discount_amount,
        "total_before_discount": total_before_discount,
        "can_edit_payment": can_edit_payment,
        "can_refund_actions": can_refund_actions,

    })



@require_POST
@staff_member_required
@permission_required("orders.can_verify_payment", raise_exception=True)
def dashboard_payment_set_status(request, payment_id: int):
    p = get_object_or_404(Payment, id=payment_id)
    form = PaymentVerifyRejectForm(request.POST, instance=p)

    if form.is_valid():
        new_status = form.cleaned_data["status"]

        # 🔒 قفل نهائي: ممنوع تغيير verified/rejected لأي شيء
        if p.status in ("verified", "rejected") and new_status != p.status:
            messages.error(request, "This payment is finalized. You cannot change it.")
            return redirect("dashboard_payment_detail", payment_id=p.id)

        # ممنوع الرجوع لـ pending بعد اتخاذ قرار
        if p.status in ("verified", "rejected") and new_status == "pending":
            messages.error(request, "Cannot revert payment back to pending.")
            return redirect("dashboard_payment_detail", payment_id=p.id)

        # لو bank transfer لازم proof عشان نسمح verified
        if p.method == "bank_transfer" and new_status == "verified" and not p.payment_proof:
            messages.error(request, "Cannot verify: missing payment proof.")
            return redirect("dashboard_payment_detail", payment_id=p.id)

        p.status = new_status
        p.save(update_fields=["status"])
        messages.success(request, f"Payment status updated to {new_status}.")

        # نفس منطق admin: لو bank_transfer verified والطلب canceled → افتحي refund pending
        if p.method == "bank_transfer" and p.status == "verified" and p.order:
            if p.order.status == "canceled" and (p.refund_status or "") == "":
                fee = max(Decimal("10.00"), (p.amount * Decimal("0.01")).quantize(Decimal("0.01")))
                fee = min(fee, Decimal("30.00"))
                refund_amount = p.amount - fee
                if refund_amount < 0:
                    refund_amount = Decimal("0.00")

                p.refund_status = "pending"
                p.refund_fee = fee
                p.refund_amount = refund_amount
                p.refund_requested_at = timezone.now()
                if not p.refund_note:
                    p.refund_note = "Refund pending. Customer should provide bank account details."
                p.save(update_fields=["refund_status","refund_fee","refund_amount","refund_requested_at","refund_note"])
                messages.info(request, "Refund opened (pending) automatically.")
    else:
        messages.error(request, "Invalid status.")

    return redirect("dashboard_payment_detail", payment_id=p.id)


@require_POST
@staff_member_required
@permission_required("orders.can_verify_payment", raise_exception=True)
def dashboard_refund_mark_processed(request, payment_id: int):
    p = get_object_or_404(Payment, id=payment_id)

    # 🔒 Refund actions مسموحة فقط لو:
    # bank_transfer + payment verified + order canceled + refund_status pending
    if (p.refund_status or "") != "pending":
        messages.error(request, "Refund is not pending.")
        return redirect("dashboard_payment_detail", payment_id=p.id)

    if not (p.method == "bank_transfer" and p.status == "verified" and p.order and p.order.status == "canceled"):
        messages.error(request, "Refund cannot be processed in the current state.")
        return redirect("dashboard_payment_detail", payment_id=p.id)


    if p.refund_status != "pending":
        messages.error(request, "Refund is not pending.")
        return redirect("dashboard_payment_detail", payment_id=p.id)

    form = RefundAdminForm(request.POST, request.FILES, instance=p)
    if not form.is_valid():
        messages.error(request, "Invalid refund data.")
        return redirect("dashboard_payment_detail", payment_id=p.id)

    # شروط admin نفسها: لازم transaction_id + proof
    if not (p.refund_transaction_id or "").strip():
        messages.error(request, "Missing refund_transaction_id.")
        return redirect("dashboard_payment_detail", payment_id=p.id)

    if not p.refund_proof:
        messages.error(request, "Missing refund_proof file.")
        return redirect("dashboard_payment_detail", payment_id=p.id)

    now = timezone.now()
    p.refund_status = "processed"
    p.refund_processed_at = now
    p.refund_processed_by = request.user
    p.refund_note = (p.refund_note or "") + f"\n[{now:%Y-%m-%d %H:%M}] Refund marked processed by admin."
    p.save(update_fields=["refund_status","refund_processed_at","refund_processed_by","refund_note","refund_transaction_id","refund_proof"])

    messages.success(request, "Refund marked as processed.")
    return redirect("dashboard_payment_detail", payment_id=p.id)


@require_POST
@staff_member_required
@permission_required("orders.can_verify_payment", raise_exception=True)
def dashboard_refund_mark_rejected(request, payment_id: int):
    p = get_object_or_404(Payment, id=payment_id)

    if (p.refund_status or "") != "pending":
        messages.error(request, "Refund is not pending.")
        return redirect("dashboard_payment_detail", payment_id=p.id)

    if not (p.method == "bank_transfer" and p.status == "verified" and p.order and p.order.status == "canceled"):
        messages.error(request, "Refund cannot be rejected in the current state.")
        return redirect("dashboard_payment_detail", payment_id=p.id)


    if p.refund_status != "pending":
        messages.error(request, "Refund is not pending.")
        return redirect("dashboard_payment_detail", payment_id=p.id)

    now = timezone.now()
    p.refund_status = "rejected"
    p.refund_processed_at = now
    p.refund_processed_by = request.user
    p.refund_note = (p.refund_note or "") + f"\n[{now:%Y-%m-%d %H:%M}] Refund marked rejected by admin."
    p.save(update_fields=["refund_status","refund_processed_at","refund_processed_by","refund_note"])

    messages.success(request, "Refund marked as rejected.")
    return redirect("dashboard_payment_detail", payment_id=p.id)



@staff_member_required
@permission_required("products.change_category", raise_exception=True)
def dashboard_catalog(request):
    # Forms (empty by default)
    cat_form = CategoryForm(prefix="cat")
    size_form = SizeForm(prefix="size")
    scent_form = ScentForm(prefix="scent")

    if request.method == "POST":
        kind = (request.POST.get("kind") or "").strip()

        if kind == "category":
            cat_form = CategoryForm(request.POST, prefix="cat")
            if cat_form.is_valid():
                cat_form.save()
                messages.success(request, "Category added.")
                return redirect("dashboard_catalog")

        elif kind == "size":
            size_form = SizeForm(request.POST, prefix="size")
            if size_form.is_valid():
                size_form.save()
                messages.success(request, "Size added.")
                return redirect("dashboard_catalog")

        elif kind == "scent":
            scent_form = ScentForm(request.POST, prefix="scent")
            if scent_form.is_valid():
                scent_form.save()
                messages.success(request, "Scent added.")
                return redirect("dashboard_catalog")
        else:
            return HttpResponseBadRequest("Invalid kind.")

    context = {
        "categories": Category.objects.all().order_by("name"),
        "sizes": Size.objects.all().order_by("name"),
        "scents": Scent.objects.all().order_by("name"),
        "cat_form": cat_form,
        "size_form": size_form,
        "scent_form": scent_form,
    }
    return render(request, "dashboard/catalog.html", context)


@staff_member_required
@permission_required("products.change_category", raise_exception=True)
def dashboard_catalog_edit(request, kind: str, obj_id: int):
    if kind == "category":
        obj = get_object_or_404(Category, id=obj_id)
        Form = CategoryForm
        prefix = "cat"
    elif kind == "size":
        obj = get_object_or_404(Size, id=obj_id)
        Form = SizeForm
        prefix = "size"
    elif kind == "scent":
        obj = get_object_or_404(Scent, id=obj_id)
        Form = ScentForm
        prefix = "scent"
    else:
        return HttpResponseBadRequest("Invalid kind.")

    if request.method == "POST":
        form = Form(request.POST, instance=obj, prefix=prefix)
        if form.is_valid():
            form.save()
            messages.success(request, "Updated.")
            return redirect("dashboard_catalog")
    else:
        form = Form(instance=obj, prefix=prefix)

    return render(request, "dashboard/catalog_edit.html", {"form": form, "kind": kind})


@require_POST
@staff_member_required
@permission_required("products.change_category", raise_exception=True)
def dashboard_catalog_delete(request, kind: str, obj_id: int):
    if kind == "category":
        obj = get_object_or_404(Category, id=obj_id)
    elif kind == "size":
        obj = get_object_or_404(Size, id=obj_id)
    elif kind == "scent":
        obj = get_object_or_404(Scent, id=obj_id)
    else:
        return HttpResponseBadRequest("Invalid kind.")

    obj.delete()
    messages.success(request, "Deleted.")
    return redirect("dashboard_catalog")



@staff_member_required
@permission_required("products.view_product", raise_exception=True)
def dashboard_products(request):
    q = (request.GET.get("q") or "").strip()
    qs = Product.objects.all().order_by("-id")
    if q:
        qs = qs.filter(name__icontains=q)

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "dashboard/products.html", {"page_obj": page_obj, "q": q})



@staff_member_required
@permission_required("products.view_product", raise_exception=True)
def dashboard_product_detail(request, product_id: int):
    product = get_object_or_404(
        Product.objects.prefetch_related("images", "variants"),
        id=product_id
    )
    variants = product.variants.select_related("size", "scent", "default_image").order_by("-id")
    images = product.images.all()

    return render(request, "dashboard/product_detail.html", {
        "product": product,
        "variants": variants,
        "images": images,
    })



@staff_member_required
@permission_required("products.change_product", raise_exception=True)
def dashboard_product_edit(request, product_id: int):
    product = get_object_or_404(Product, id=product_id)
    if request.method == "POST":
        form = ProductEditForm(request.POST, instance=product)
        if form.is_valid():
            form.save()
            messages.success(request, "Product updated.")
            return redirect("dashboard_product_detail", product_id=product.id)
        messages.error(request, "Fix the errors below.")
    else:
        form = ProductEditForm(instance=product)

    return render(request, "dashboard/product_edit.html", {"form": form, "product": product})



@staff_member_required
@permission_required("products.change_productvariant", raise_exception=True)
def dashboard_variant_edit(request, variant_id: int):
    v = get_object_or_404(ProductVariant, id=variant_id)

    # ✅ فلترة default_image لصور نفس المنتج
    product_id = v.product_id

    if request.method == "POST":
        form = VariantEditForm(request.POST, request.FILES, instance=v)
        # مهم: لو عندك clean قوي مثل VariantCreateForm انسخيه هنا
        if form.is_valid():
            form.save()
            messages.success(request, "Variant updated.")
            return redirect("dashboard_product_detail", product_id=v.product_id)
        messages.error(request, "Fix the errors below.")
    else:
        form = VariantEditForm(instance=v)

    # فلترة قائمة الصور
    form.fields["default_image"].queryset = ProductImage.objects.filter(product_id=product_id)
    form.fields["default_image"].required = True

    return render(request, "dashboard/variant_edit.html", {"form": form, "variant": v})


@require_POST
@staff_member_required
@permission_required("products.delete_productvariant", raise_exception=True)
def dashboard_variant_delete(request, variant_id: int):
    v = get_object_or_404(ProductVariant, id=variant_id)
    pid = v.product_id
    v.delete()
    messages.success(request, "Variant deleted.")
    return redirect("dashboard_product_detail", product_id=pid)




@staff_member_required
@permission_required("products.view_productvariant", raise_exception=True)
def dashboard_variants(request):
    q = (request.GET.get("q") or "").strip()
    qs = ProductVariant.objects.select_related("product", "size", "scent").order_by("-id")

    if q:
        qs = qs.filter(
            Q(product__name__icontains=q) |
            Q(sku__icontains=q) |
            Q(size__name__icontains=q) |
            Q(scent__name__icontains=q)
        )

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "dashboard/variants.html", {"page_obj": page_obj, "q": q})



@staff_member_required
@permission_required("orders.view_deliveryfee", raise_exception=True)
def dashboard_delivery_fees(request):
    fees = DeliveryFee.objects.order_by("province_name")
    return render(request, "dashboard/delivery_fees.html", {"fees": fees})


@staff_member_required
@permission_required("orders.add_deliveryfee", raise_exception=True)
def dashboard_delivery_fee_create(request):
    if request.method == "POST":
        form = DeliveryFeeForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Delivery fee added.")
            return redirect("dashboard_delivery_fees")
    else:
        form = DeliveryFeeForm()
    return render(request, "dashboard/delivery_fee_form.html", {"form": form})


@staff_member_required
@permission_required("orders.change_deliveryfee", raise_exception=True)
def dashboard_delivery_fee_edit(request, fee_id):
    fee = get_object_or_404(DeliveryFee, id=fee_id)
    if request.method == "POST":
        form = DeliveryFeeForm(request.POST, instance=fee)
        if form.is_valid():
            form.save()
            messages.success(request, "Delivery fee updated.")
            return redirect("dashboard_delivery_fees")
    else:
        form = DeliveryFeeForm(instance=fee)
    return render(request, "dashboard/delivery_fee_form.html", {"form": form, "fee": fee})


@staff_member_required
@require_POST
@permission_required("orders.delete_deliveryfee", raise_exception=True)
def dashboard_delivery_fee_delete(request, fee_id):
    fee = get_object_or_404(DeliveryFee, id=fee_id)
    fee.delete()
    messages.success(request, "Delivery fee deleted.")
    return redirect("dashboard_delivery_fees")




@staff_member_required
@permission_required("accounts.view_user", raise_exception=True)
def dashboard_user_detail(request, user_id: int):
    u = get_object_or_404(User, id=user_id)

    # Cart
    cart = Cart.objects.filter(user=u).first()
    cart_items = (
        CartItem.objects
        .filter(cart=cart)
        .select_related("product_variant", "product_variant__product", "product_variant__size", "product_variant__scent")
        .order_by("-id")
        if cart else CartItem.objects.none()
    )

    # Wishlist
    wishlist = Wishlist.objects.filter(user=u).first()
    wishlist_items = (
        WishlistItem.objects
        .filter(wishlist=wishlist)
        .select_related("product_variant", "product_variant__product", "product_variant__size", "product_variant__scent")
        .order_by("-id")
        if wishlist else WishlistItem.objects.none()
    )

    # (اختياري) آخر الطلبات
    orders = Order.objects.filter(user=u).order_by("-created_at")[:10]

    # (اختياري) آخر المدفوعات
    payments = Payment.objects.filter(user=u).select_related("order").order_by("-created_at")[:10]

    context = {
        "u": u,
        "cart": cart,
        "cart_items": cart_items,
        "wishlist": wishlist,
        "wishlist_items": wishlist_items,
        "orders": orders,
        "payments": payments,
    }
    return render(request, "dashboard/user_detail.html", context)



@staff_member_required
@require_POST
@permission_required("orders.delete_cartitem", raise_exception=True)
def dashboard_cart_item_delete(request, item_id):
    item = get_object_or_404(CartItem, id=item_id)
    user_id = item.cart.user_id
    item.delete()
    messages.success(request, "Cart item deleted.")
    return redirect("dashboard_user_detail", user_id=user_id)


@staff_member_required
@require_POST
@permission_required("orders.delete_cartitem", raise_exception=True)
def dashboard_cart_clear(request, user_id):
    cart = get_object_or_404(Cart, user_id=user_id)
    cart.items.all().delete()
    messages.success(request, "Cart cleared.")
    return redirect("dashboard_user_detail", user_id=user_id)


@staff_member_required
@require_POST
@permission_required("orders.delete_wishlistitem", raise_exception=True)
def dashboard_wishlist_item_delete(request, item_id):
    item = get_object_or_404(WishlistItem, id=item_id)
    user_id = item.wishlist.user_id
    item.delete()
    messages.success(request, "Wishlist item deleted.")
    return redirect("dashboard_user_detail", user_id=user_id)


@staff_member_required
@require_POST
@permission_required("orders.delete_wishlistitem", raise_exception=True)
def dashboard_wishlist_clear(request, user_id):
    wishlist = get_object_or_404(Wishlist, user_id=user_id)
    wishlist.items.all().delete()
    messages.success(request, "Wishlist cleared.")
    return redirect("dashboard_user_detail", user_id=user_id)



@staff_member_required
def dashboard_sales(request):
    q = (request.GET.get("q") or "").strip()
    status = (request.GET.get("status") or "").strip()  # active/upcoming/ended/paused

    qs = Sale.objects.all().annotate(variants_count=Count("product_sales")).order_by("-start_time")

    if q:
        qs = qs.filter(name__icontains=q)

    # status filter (based on computed logic)
    now = timezone.now()
    if status == "active":
        qs = qs.filter(is_paused=False, start_time__lte=now, end_time__gte=now)
    elif status == "paused":
        qs = qs.filter(is_paused=True, start_time__lte=now, end_time__gte=now)
    elif status == "upcoming":
        qs = qs.filter(start_time__gt=now)
    elif status == "ended":
        qs = qs.filter(end_time__lt=now)

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "dashboard/sales.html", {
        "page_obj": page_obj,
        "q": q,
        "status": status,
        "now": now,
    })


@staff_member_required
@permission_required("products.can_manage_sales", raise_exception=True)
def dashboard_sale_create(request):
    if request.method == "POST":
        form = SaleForm(request.POST)
        if form.is_valid():
            sale = form.save()
            messages.success(request, "Sale created.")
            return redirect("dashboard_sale_detail", sale_id=sale.id)
        messages.error(request, "Please fix the errors below.")
    else:
        form = SaleForm()
    return render(request, "dashboard/sale_form.html", {"form": form, "mode": "create"})


@staff_member_required
@permission_required("products.can_manage_sales", raise_exception=True)
def dashboard_sale_edit(request, sale_id: int):
    sale = get_object_or_404(Sale, id=sale_id)
    if request.method == "POST":
        form = SaleForm(request.POST, instance=sale)
        if form.is_valid():
            form.save()
            messages.success(request, "Sale updated.")
            return redirect("dashboard_sale_detail", sale_id=sale.id)
        messages.error(request, "Please fix the errors below.")
    else:
        form = SaleForm(instance=sale)
    return render(request, "dashboard/sale_form.html", {"form": form, "mode": "edit", "sale": sale})


@staff_member_required
def dashboard_sale_detail(request, sale_id: int):
    sale = get_object_or_404(Sale, id=sale_id)
    items = (
        ProductSale.objects
        .select_related("sale", "product_variant", "product_variant__product", "product_variant__size", "product_variant__scent")
        .filter(sale=sale)
        .order_by("-id")
    )
    return render(request, "dashboard/sale_detail.html", {
        "sale": sale,
        "items": items,
        "now": timezone.now(),
    })


@require_POST
@staff_member_required
@permission_required("products.can_manage_sales", raise_exception=True)
def dashboard_sale_toggle_pause(request, sale_id: int):
    sale = get_object_or_404(Sale, id=sale_id)
    now = timezone.now()

    # لو انتهت sale ما نخليها "ترجع" active
    if now > sale.end_time and sale.is_paused:
        messages.error(request, "Sale has ended. It cannot be resumed.")
        return redirect("dashboard_sale_detail", sale_id=sale.id)

    sale.is_paused = not sale.is_paused
    sale.save(update_fields=["is_paused"])
    messages.success(request, "Sale updated.")
    return redirect(request.META.get("HTTP_REFERER", "dashboard_sale_detail"))


@staff_member_required
@permission_required("products.can_manage_product_sales", raise_exception=True)
def dashboard_sale_add_variants(request, sale_id: int):
    sale = get_object_or_404(Sale, id=sale_id)
    now = timezone.now()

    # ممنوع إضافة variants لسيل منتهية
    if now > sale.end_time:
        messages.error(request, "Sale has ended. You can't add variants.")
        return redirect("dashboard_sale_detail", sale_id=sale.id)

    q = (request.GET.get("q") or "").strip()

    qs = (
        ProductVariant.objects
        .select_related("product", "size", "scent")
        .exclude(product_sales__sale=sale)
        .exclude(
            product_sales__sale__start_time__lt=sale.end_time,
            product_sales__sale__end_time__gt=sale.start_time,
        )
        .order_by("-id")
        .distinct()
    )

    if q:
        qs = qs.filter(product__name__icontains=q)

    if request.method == "POST":
        ids = request.POST.getlist("variant_ids")
        variants = qs.filter(id__in=ids)

        created = 0
        for v in variants:
            ps = ProductSale(sale=sale, product_variant=v)
            try:
                ps.full_clean()  # يطبق قيود expired + overlap
                ps.save()
                created += 1
            except ValidationError as e:
                # نعرض رسالة مختصرة
                messages.error(request, f"Variant {v.id}: {str(e)}")

        if created:
            messages.success(request, f"Added {created} variants.")
        return redirect("dashboard_sale_detail", sale_id=sale.id)

    return render(request, "dashboard/sale_add_variants.html", {
        "sale": sale,
        "q": q,
        "variants": qs[:200],  # UI خفيف (ممكن لاحقًا paginate)
    })


@require_POST
@staff_member_required
@permission_required("products.can_manage_product_sales", raise_exception=True)
def dashboard_product_sale_toggle_pause(request, ps_id: int):
    ps = get_object_or_404(ProductSale.objects.select_related("sale"), id=ps_id)
    now = timezone.now()

    if now > ps.sale.end_time and ps.is_paused:
        messages.error(request, "Sale ended. Variant cannot be resumed.")
        return redirect("dashboard_sale_detail", sale_id=ps.sale_id)

    ps.is_paused = not ps.is_paused
    ps.save(update_fields=["is_paused"])
    messages.success(request, "Variant sale updated.")
    return redirect(request.META.get("HTTP_REFERER", "dashboard_sale_detail"))


@require_POST
@staff_member_required
@permission_required("products.can_manage_product_sales", raise_exception=True)
def dashboard_product_sale_remove(request, ps_id: int):
    ps = get_object_or_404(ProductSale, id=ps_id)
    sale_id = ps.sale_id
    ps.delete()
    messages.success(request, "Variant removed from sale.")
    return redirect("dashboard_sale_detail", sale_id=sale_id)

@staff_member_required
def dashboard_check_notifications(request):
    """
    يرجع عدد الإشعارات غير المقروءة للمسؤول بصيغة JSON.
    هذا يسمح للـ JS بعرض صوت أو toast في أي صفحة بالداشبورد.
    """
    unread_count = Notification.objects.filter(target_role="admin", is_read=False).count()
    
    # نقدر نرجع حتى آخر 5 إشعارات لو حبيتي
    latest_notifs = Notification.objects.filter(target_role="admin").order_by("-created_at")[:5]
    notifs_list = [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "created_at": n.created_at.strftime("%Y-%m-%d %H:%M")
        }
        for n in latest_notifs
    ]
    
    return JsonResponse({
        "unread_count": unread_count,
        "latest": notifs_list,
    })
