from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Order, Cart, CartItem, OrderItem, Payment, DeliveryFee, Wishlist, WishlistItem
from products.models import ProductVariant, Product
from accounts.models import User
from django.http import Http404
from django.db import transaction
from decimal import Decimal
from django.views.decorators.http import require_POST
from django.http import JsonResponse
import json
from django.views.decorators.http import require_http_methods
from django.http import HttpResponseBadRequest
import random


@login_required
def orders_list(request):
    status = request.GET.get('status', 'all')

    orders = Order.objects.filter(
        user=request.user
    ).order_by('-created_at')

    if status == 'processing':
        orders = orders.filter(
            status__in=['pending', 'confirmed', 'processing']
        )

    elif status == 'on_the_way':
        orders = orders.filter(status='shipped')

    elif status != 'all':
        orders = orders.filter(status=status)

    context = {
        'orders': orders,
        'current_status': status,
    }
    return render(request, 'orders/orders_list.html', context)




@login_required(login_url="login")
def order_detail(request, order_id):

    order = get_object_or_404(
        Order.objects
        .select_related("payment", "shipment")
        .prefetch_related("items__product_variant__product__images"),
        id=order_id,
        user=request.user  # 🔐 أهم سطر
    )

    # 🔐 SECURITY: ممنوع مستخدم يشوف Order مش حقه
    if order.user and order.user != request.user:
        raise Http404()

    # ===== ORDER TIMELINE =====
    ORDER_FLOW = ["pending", "confirmed", "processing", "shipped", "delivered"]

    current_index = (
        ORDER_FLOW.index(order.status)
        if order.status in ORDER_FLOW
        else -1
    )

    timeline = []
    for index, status in enumerate(ORDER_FLOW):
        timeline.append({
            "status": status,
            "label": dict(Order.ORDER_STATUS)[status],
            "done": index <= current_index
        })

    return render(request, "orders/order_detail.html", {
        "order": order,
        "timeline": timeline
    })





@login_required(login_url="login")
def cart_view(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)

    items = cart.items.select_related(
        "product_variant",
        "product_variant__product"
    )

    subtotal = Decimal("0.00")

    for item in items:
        price = item.product_variant.get_discounted_price()
        subtotal += price * item.quantity

    context = {
        "cart": cart,
        "items": items,
        "subtotal": subtotal,
    }

    return render(request, "orders/cart.html", context)





@login_required(login_url="login")
def checkout_view(request):
    user = request.user
    cart = Cart.objects.get(user=user)

    # =========================
    # GET SELECTED ITEMS
    # =========================
    if request.method == "POST":
        selected_ids = request.POST.get("selected_items", "")
        if selected_ids:
            request.session["checkout_items"] = selected_ids
            
        return redirect("orders:checkout")  # بعد تحديد العناصر و النقاط

    selected_ids = request.session.get("checkout_items", "")
    if not selected_ids:
        return redirect("orders:cart")

    selected_ids = selected_ids.split(",")

    items = cart.items.select_related("product_variant").filter(id__in=selected_ids)
    if not items.exists():
        return redirect("orders:cart")

    # =========================
    # CALCULATE TOTAL
    # =========================
    cart_total = Decimal("0.00")
    for item in items:
        cart_total += item.product_variant.get_discounted_price() * item.quantity

    # =========================
    # AVAILABLE POINT OPTIONS (DISPLAY ONLY)
    # =========================
    available_options = []
    if cart_total >= 200 and user.points_balance >= 50:
        available_options.append({"points": 50, "percentage": 5})
    if cart_total >= 500 and user.points_balance >= 100:
        available_options.append({"points": 100, "percentage": 10})

    return render(request, "orders/checkout.html", {
        "items": items,
        "cart_total": cart_total,
        "available_options": available_options,
        "user_points": user.points_balance,
    })










@login_required(login_url="login")
@require_POST
def add_to_cart(request):
    variant_id = request.POST.get("variant_id")
    qty = request.POST.get("quantity", 1)

    try:
        qty = int(qty)
        if qty < 1:
            raise ValueError
    except ValueError:
        return JsonResponse({"error": "Invalid quantity"}, status=400)

    variant = get_object_or_404(ProductVariant, id=variant_id)

    # 🔐 SECURITY
    if variant.stock < qty:
        return JsonResponse({"error": "Out of stock"}, status=400)

    cart, _ = Cart.objects.get_or_create(user=request.user)

    item, created = CartItem.objects.get_or_create(
        cart=cart,
        product_variant=variant,
        defaults={"quantity": qty}
    )

    if not created:
        if item.quantity + qty > variant.stock:
            return JsonResponse({"error": "Not enough stock"}, status=400)
        item.quantity += qty
        item.save()

    return JsonResponse({
        "success": True,
        "cart_qty": cart.items.count()
    })






@require_POST
@login_required
def update_cart_item(request):
    data = json.loads(request.body)
    item = get_object_or_404(
        CartItem,
        id=data["item_id"],
        cart__user=request.user
    )

    if data["action"] == "plus":
        if item.quantity < item.product_variant.stock:
            item.quantity += 1
    else:
        if item.quantity > 1:
            item.quantity -= 1

    item.save()
    return JsonResponse({"success": True})






@require_POST
@login_required
def remove_cart_item(request):
    data = json.loads(request.body)
    CartItem.objects.filter(
        id=data["item_id"],
        cart__user=request.user
    ).delete()
    return JsonResponse({"success": True})



@login_required
@require_http_methods(["GET", "POST"])
def place_order(request):
    user = request.user
    cart = get_object_or_404(Cart, user=user)

    # =========================
    # GET SELECTED ITEMS FROM SESSION
    # =========================
    selected_ids = request.session.get("checkout_items")
    if not selected_ids:
        return redirect("orders:cart")

    selected_ids = selected_ids.split(",")
    cart_items = cart.items.select_related("product_variant").filter(id__in=selected_ids)
    if not cart_items.exists():
        return redirect("orders:cart")

    delivery_fees = DeliveryFee.objects.all()


    # =========================
    # SUBTOTAL (FOR DISPLAY)
    # =========================
    subtotal = Decimal("0.00")
    for item in cart_items:
        subtotal += item.product_variant.get_discounted_price() * item.quantity

    # =========================
    # AVAILABLE POINT OPTIONS (DISPLAY)
    # =========================
    available_options = []
    if subtotal >= 200 and user.points_balance >= 50:
        available_options.append({"points": 50, "percentage": 5})
    if subtotal >= 500 and user.points_balance >= 100:
        available_options.append({"points": 100, "percentage": 10})

    error_message = None  # ⭐ للرسائل الأنيقة

    if request.method == "POST":
        province_id = request.POST.get("province")
        phone = request.POST.get("phone")
        city = request.POST.get("city")
        address_details = request.POST.get("address_details")
        payment_method = request.POST.get("payment_method")
        payment_proof = request.FILES.get("payment_proof")
        # بعد: (نستلمها مباشرة من POST)
        points_used = request.POST.get("points_used", 0)
        try:
            points_used = int(points_used)
        except ValueError:
            points_used = 0

        # ===== BASIC VALIDATION =====
        if not all([province_id, phone, city, address_details, payment_method]):
            error_message = "Please fill all required fields."
        # 🚨 BANK TRANSFER VALIDATION
        elif payment_method == "bank_transfer" and not payment_proof:
            error_message = "Please upload payment proof for bank transfer."

        if error_message:
            return render(request, "orders/place_order.html", {
                "cart_items": cart_items,
                "delivery_fees": delivery_fees,
                "user": user,
                "subtotal": subtotal,
                "available_options": available_options,
                "error_message": error_message,
            })


        delivery_fee = get_object_or_404(DeliveryFee, id=province_id)

        # =========================
        # SUBTOTALjsdkmslklsmcldsmlsmclmdslcmldsmcldsmclmsd
        # =========================
        subtotal = Decimal("0.00")
        for item in cart_items:
            subtotal += item.product_variant.get_discounted_price() * item.quantity

        # =========================
        # ALLOWED POINT OPTIONS (SECURITY)
        # =========================
        allowed_options = {}
        if subtotal >= 200 and user.points_balance >= 50:
            allowed_options[50] = Decimal("0.05")
        if subtotal >= 500 and user.points_balance >= 100:
            allowed_options[100] = Decimal("0.10")

        # =========================
        # VALIDATE POINTS
        # =========================
        discount = Decimal("0.00")
        if points_used > 0:
            if points_used not in allowed_options:
                return redirect("orders:checkout")
            if user.points_balance < points_used:
                return redirect("orders:checkout")
            discount = subtotal * allowed_options[points_used]

        total_after_discount = subtotal - discount

        # =========================
        # CREATE ORDER
        # =========================
        order = Order.objects.create(
            user=user,
            phone_number=phone,
            province=delivery_fee.province_name,
            city=city,
            address_details=address_details,
            delivery_fee=delivery_fee,
            total_price=total_after_discount,
            total_points_used=points_used
        )

        # =========================
        # CREATE ORDER ITEMS
        # =========================
        for item in cart_items:
            OrderItem.objects.create(
                order=order,
                product_variant=item.product_variant,
                name=str(item.product_variant),
                price=item.product_variant.get_discounted_price(),
                quantity=item.quantity
            )

        # =========================
        # PAYMENT
        # =========================
        Payment.objects.create(
            order=order,
            user=user,
            amount=total_after_discount,
            method=payment_method,
            payment_proof=payment_proof if payment_method == "bank_transfer" else None
        )

        # =========================
        # DEDUCT POINTS FROM USER
        # =========================
        if points_used > 0:
            user.points_balance -= points_used
            user.save()

        # =========================
        # SAVE AUTOFILL DATA
        # =========================
        user.last_phone_number = phone
        user.last_address_city = city
        user.last_address_street = delivery_fee.province_name
        user.last_address_house_number = address_details
        user.save()

        # =========================
        # DELETE ONLY ORDERED ITEMS
        # =========================
        cart_items.delete()

        # =========================
        # CLEAN SESSION
        # =========================
        if "checkout_items" in request.session:
            del request.session["checkout_items"]
        if "points_used" in request.session:
            del request.session["points_used"]

        return redirect("orders:order_detail", order_id=order.id)

    return render(request, "orders/place_order.html", {
        "cart_items": cart_items,
        "delivery_fees": delivery_fees,
        "user": user,
        "subtotal": subtotal,
        "available_options": available_options,
    })



    ############
    # wishlist
    ############
def get_user_wishlist(user):
    wishlist, created = Wishlist.objects.get_or_create(user=user)
    return wishlist


@login_required
def toggle_wishlist(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid request"}, status=400)

    variant_id = request.POST.get("variant_id")
    if not variant_id:
        return JsonResponse({"error": "Missing variant"}, status=400)

    wishlist = get_user_wishlist(request.user)
    variant = get_object_or_404(ProductVariant, id=variant_id)

    item = WishlistItem.objects.filter(
        wishlist=wishlist,
        product_variant=variant
    )

    if item.exists():
        item.delete()
        return JsonResponse({"added": False})

    WishlistItem.objects.create(
        wishlist=wishlist,
        product_variant=variant
    )
    return JsonResponse({"added": True})


@login_required
def wishlist_view(request):
    wishlist = get_user_wishlist(request.user)

    items = wishlist.items.select_related(
        "product_variant",
        "product_variant__product"
    )

    # You may also like
    suggestions = (
        ProductVariant.objects
        .select_related("product", "default_image")
        .filter(stock__gt=0)
        .exclude(
            id__in=items.values_list("product_variant_id", flat=True)
        )[:4]
    )

    return render(request, "orders/wishlist.html", {
        "items": items,
        "suggestions": suggestions
    })
