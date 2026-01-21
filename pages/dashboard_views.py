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
from orders.models import Order, OrderItem
from products.models import ProductVariant, Review
from notifications.models import Notification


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

    qs = Order.objects.select_related("user", "delivery_fee").order_by("-created_at")
    if status:
        qs = qs.filter(status=status)
    if q:
        qs = qs.filter(phone_number__icontains=q) | qs.filter(city__icontains=q) | qs.filter(province__icontains=q)

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "status": status,
        "q": q,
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

    # عناصر الطلب (لو اسم related_name عندك مختلف عدليه)
    # الأكثر شيوعًا: order.items أو order.order_items
    items = getattr(order, "items", None)
    if items is None:
        # جربي اسم ثاني شائع
        items = getattr(order, "order_items", None)
    if items is None:
        # fallback: من OrderItem مباشرة
        items = OrderItem.objects.filter(order=order)

    context = {
        "order": order,
        "items": items.all() if hasattr(items, "all") else items,
        "status_choices": Order.ORDER_STATUS,
    }
    return render(request, "dashboard/order_detail.html", context)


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
