from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.db.models import Sum, Count, F
from django.db.models.functions import TruncDate
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models import Q
from django.http import HttpResponseForbidden

from accounts.models import User
from accounts.models import UserFlagLog
from orders.models import Order, OrderItem
from products.models import ProductVariant, Review
from notifications.models import Notification
from .dashboard_forms import (
    UserCreateForm, UserUpdateForm, UserFlagLogForm,
    OrderUpdateForm, StockUpdateForm,
    ProductCreateForm, VariantCreateForm
)
from orders.models import Payment
from .dashboard_forms import PaymentVerifyRejectForm, RefundAdminForm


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
    status = request.GET.get("status", "").strip()
    q = request.GET.get("q", "").strip()

    pay_method = request.GET.get("pay_method", "").strip()          # NEW
    pay_status = request.GET.get("pay_status", "").strip()          # NEW
    refund_status = request.GET.get("refund_status", "").strip()    # NEW

    qs = Order.objects.select_related("user").order_by("-created_at")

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


@require_POST
@staff_member_required
def dashboard_variant_stock_update(request, variant_id: int):
    v = get_object_or_404(ProductVariant, id=variant_id)
    form = StockUpdateForm(request.POST, instance=v)
    if form.is_valid():
        form.save()
        messages.success(request, "Stock updated.")
    else:
        messages.error(request, "Invalid stock.")
    return redirect(request.META.get("HTTP_REFERER", "dashboard_inventory"))


@staff_member_required
def dashboard_product_create(request):
    if request.method == "POST":
        form = ProductCreateForm(request.POST)
        if form.is_valid():
            p = form.save()
            messages.success(request, "Product created.")
            return redirect("dashboard_variant_create")  # بعدها تضيفي variant
    else:
        form = ProductCreateForm()
    return render(request, "dashboard/product_form.html", {"form": form})


@staff_member_required
def dashboard_variant_create(request):
    if request.method == "POST":
        form = VariantCreateForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Variant created.")
            return redirect("dashboard_inventory")
    else:
        form = VariantCreateForm()
    return render(request, "dashboard/variant_form.html", {"form": form})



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
        Order.objects.select_related("user").prefetch_related("items"),
        id=order_id,
    )

    context = {
        "order": order,
        "items": order.items.all(),  # ✅ related_name="items"
        "status_choices": Order.ORDER_STATUS,
        "form": OrderUpdateForm(instance=order),
    }
    return render(request, "dashboard/order_detail.html", context)



@require_POST
@staff_member_required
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
def dashboard_order_update_status(request, order_id: int):
    order = get_object_or_404(Order, id=order_id)
    new_status = (request.POST.get("status") or "").strip()

    valid_statuses = {s for s, _ in Order.ORDER_STATUS}
    if new_status not in valid_statuses:
        messages.error(request, "Invalid status.")
        return redirect("dashboard_order_detail", order_id=order.id)

    order.status = new_status
    order.save(update_fields=["status"])
    messages.success(request, f"Order status updated to {new_status}.")
    return redirect("dashboard_order_detail", order_id=order.id)


@staff_member_required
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
def dashboard_user_create(request):
    if request.method == "POST":
        form = UserCreateForm(request.POST)
        if form.is_valid():
            # حماية: فقط superuser يقدر ينشئ superuser
            if form.cleaned_data.get("is_superuser") and not request.user.is_superuser:
                return HttpResponseForbidden("Only superusers can create superusers.")
            u = form.save()
            messages.success(request, "User created.")
            return redirect("dashboard_user_edit", user_id=u.id)
    else:
        form = UserCreateForm()
    return render(request, "dashboard/user_form.html", {"form": form, "mode": "create"})


@staff_member_required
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



@staff_member_required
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

    return render(request, "dashboard/payments.html", {
        "page_obj": page_obj,
        "method": method,
        "status": status,
        "refund_status": refund_status,
        "q": q,
    })


@staff_member_required
def dashboard_payment_detail(request, payment_id: int):
    p = get_object_or_404(Payment.objects.select_related("order", "user"), id=payment_id)

    verify_form = PaymentVerifyRejectForm(instance=p)
    refund_form = RefundAdminForm(instance=p)

    return render(request, "dashboard/payment_detail.html", {
        "p": p,
        "verify_form": verify_form,
        "refund_form": refund_form,
    })


@require_POST
@staff_member_required
def dashboard_payment_set_status(request, payment_id: int):
    p = get_object_or_404(Payment, id=payment_id)
    form = PaymentVerifyRejectForm(request.POST, instance=p)

    if form.is_valid():
        new_status = form.cleaned_data["status"]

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
def dashboard_refund_mark_processed(request, payment_id: int):
    p = get_object_or_404(Payment, id=payment_id)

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
def dashboard_refund_mark_rejected(request, payment_id: int):
    p = get_object_or_404(Payment, id=payment_id)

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
