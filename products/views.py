##views.py
#عرض كل المنتجات + أول Variant لكل منتج

from urllib import request
from django.shortcuts import render, get_object_or_404

import products
from products.utils.product_helpers import get_product_display_data
from .models import Product,Category ,ProductSale, ProductVariant, Review, ProductImage, Scent, Size

#the 2 below are for product recommendation:
from decimal import Decimal
from django.db.models import Q, Count

from django.utils import timezone

from orders.models import Wishlist
from products.models import ReviewLike
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseBadRequest
from django.db import transaction
from notifications.utils import send_notification

#imports for search

# rate limiting removed for search endpoint per request


def product_list(request, category_slug=None):
    product_qs = Product.objects.available().prefetch_related(
        "variants",
        "images",
        "categories"
    )



    # =====================
    # URL Category
    # =====================
    category = None
    if category_slug:
        category = get_object_or_404(Category, slug=category_slug)
        product_qs = product_qs.filter(categories=category)



    # =====================
    # Query Params
    # =====================
    skin = request.GET.get("skin")
    gender = request.GET.get("gender")
    sort = request.GET.get("sort")
    flash = request.GET.get("flash")   # ⬅️ جديد

    
    if skin:
        product_qs = product_qs.filter(categories__slug=skin)

    if gender:
        product_qs = product_qs.filter(categories__slug=gender)

    product_qs = product_qs.distinct()

    now = timezone.now()

######here
    from products.utils.product_helpers import get_product_display_data

    product_data = []

    for product in product_qs:
        data = get_product_display_data(product, with_timer=True)
        if not data:
            continue

        if request.GET.get("flash") == "1" and not data["has_sale"]:
            continue

        product_data.append({
            "id": product.id,
            "name": product.name,
            "price": data["price"],
            "discounted_price": data["discounted_price"],
            "has_sale": data["has_sale"],
            "sale_end": data["sale_end"],
            "image": data["image"],
            "created_at": product.created_at,
        })

###to here
    # =====================
    # Sorting
    # =====================
    if sort == "new":
        product_data.sort(key=lambda x: x["created_at"], reverse=True)
    elif sort == "price_low":
        product_data.sort(key=lambda x: x["price"] or 0)
    elif sort == "price_high":
        product_data.sort(key=lambda x: x["price"] or 0, reverse=True)

    context = {
        "products": product_data,
        "category": category,
        "active_skin": skin,
        "active_gender": gender,
        "active_sort": sort,
        "flash": flash,
    }

    return render(request, "products/products.html", context)


#################################################product_detail


def product_detail(request, product_id):
    # جلب المنتج
    product = get_object_or_404(Product, id=product_id)

    # جلب الـ variants المرتبطة بالمنتج
    
    #variants = product.variants.select_related("size", "scent", "default_image").all()
    
    variants = product.variants.select_related(
        "size", "scent", "default_image"
    )

    available_variants = variants.filter(stock__gt=0)
    is_available = available_variants.exists()
                                    #############

    # ===========================
    # ⭐ NEW: variant from query
    # ===========================
    variant_id = request.GET.get("variant")
    active_variant = None

    if variant_id:
        active_variant = variants.filter(id=variant_id).first()

    # fallback — نفس منطقك السابق
    if not active_variant:
        active_variant = (
            available_variants.first()
            if is_available
            else variants.first()
        )


    # ===========================
    # ❤️ Wishlist check
    # ===========================
    in_wishlist = False

    if request.user.is_authenticated and active_variant:
        wishlist = Wishlist.objects.filter(user=request.user).first()
        if wishlist:
            in_wishlist = wishlist.items.filter(
                product_variant=active_variant
            ).exists()

    # تحويل sizes وscents إلى list لتجنب مشاكل الـ set في التيمبلت
    
    sizes = variants.values_list("size", flat=True).distinct()
    scents = variants.values_list("scent", flat=True).distinct()

    # اختيار أول variant نشط بشكل آمن
    #active_variant = variants.first() if variants.exists() else None
    #active_variant = available_variants.first() if is_available else variants.first()

    # images for active variant (ProductVariant doesn't own images)
    # prefer the variant's default_image if set, otherwise fall back to product images
    if active_variant:
        if active_variant.default_image:
            images = [active_variant.default_image]
        else:
            images = list(product.images.all())
    else:
        images = list(product.images.all())

    # السعر الأساسي للمقارنة
    base_price = active_variant.price if active_variant else Decimal("0.00")

    # جلب التعليقات
    reviews = product.reviews.all()

    # -----------------------------
    #      🔥 المنتجات المقترحة 🔥
    # -----------------------------

    # الفئات المرتبطة بالمنتج الحالي
    categories = product.categories.all()

    # البداية: منتجات من نفس الفئات
    related = Product.objects.available().filter(
        categories__in=categories
    ).exclude(id=product.id)

    # نفس الحجم أو نفس الرائحة إن وُجدت
    size_ids = variants.values_list("size_id", flat=True)
    scent_ids = variants.values_list("scent_id", flat=True)

    related = related.filter(
        Q(variants__size_id__in=size_ids) |
        Q(variants__scent_id__in=scent_ids)
    ).distinct()

    # نطاق سعر قريب ±25%
    price_low = base_price * Decimal("0.75")
    price_high = base_price * Decimal("1.25")

    related = related.filter(
        variants__price__gte=price_low,
        variants__price__lte=price_high
    )

    # ترتيب حسب عدد الفئات المشتركة ثم السعر الأقرب
    related = related.annotate(
        common_categories=Count("categories")
    ).order_by("-common_categories")[:8]

    # fallback إذا كان المنتج فريد جدًا
    if not related.exists():
        related = Product.objects.available().exclude(id=product.id)[:8]
#############here

    from products.utils.product_helpers import get_product_display_data

    related_products = []

    for p in related:
        data = get_product_display_data(p)
        if data:
            related_products.append(data)

            ######to here

    # Prepare a JSON-serializable structure for variants (safe for inline JS)
    variant_json = []

    for v in variants:
        if v.default_image:
            img = v.default_image.image.url
        else:
            first_img = v.product.images.first()
            img = first_img.image.url if first_img and first_img.image else None

        variant_json.append({
            "id": v.id,
            "size": v.size_id,
            "scent": v.scent_id,
            "price": float(v.price),
            "discount_price": float(v.get_discounted_price()),
            "has_sale": bool(v.get_active_sale()),
            "end_time": v.get_sale_expiry().isoformat() if v.get_sale_expiry() else None,
            "description": v.description or "",
            "default_image": img,
            "stock": v.stock,
            "is_available": v.stock > 0,
        })


    context = {
        "product": product,
        "variants": variants,
        "variant_json": variant_json,
        "sizes": Size.objects.filter(id__in=sizes),#sizes,
        "scents": Scent.objects.filter(id__in=scents),#scents,
        "images": product.images.all(), #images,
        "reviews": reviews,
        "active_variant": active_variant,
        #"related": related,
        "related_products": related_products,
        "in_wishlist": in_wishlist,
        "is_available": is_available,
        "available_variants": available_variants,
    }

    # liked reviews by current user (ids)
    liked_review_ids = []
    if request.user.is_authenticated:
        liked_review_ids = list(
            ReviewLike.objects.filter(user=request.user, review__product=product).values_list('review_id', flat=True)
        )

    context["liked_review_ids"] = liked_review_ids

    return render(request, "products/product_detail.html", context)

@login_required
def toggle_review_like(request, review_id):
    print("🔥 TOGGLE REVIEW LIKE CALLED")

    if request.method != 'POST':
        return HttpResponseBadRequest('Only POST')

    user = request.user
    from .models import Review, ReviewLike
    review = get_object_or_404(Review, id=review_id)

    owner = review.customer

    # ❌ لا ترسل إشعار لو صاحب التعليق هو نفسه اللي ضغط لايك
    notify_owner = owner != user

    with transaction.atomic():
        # Correctly detect existing like (don't use get_or_create() here)
        existing = ReviewLike.objects.filter(review=review, user=user).first()

        if existing:
            existing.delete()
            owner.points_balance = max(0, owner.points_balance - 1)
            owner.save(update_fields=['points_balance'])

            if notify_owner:
                send_notification(
                    user=owner,
                    title="Interaction removed",
                    message=(
                        f"An interaction was removed from your comment. "
                        f"You lost 1 point. Total: {owner.points_balance}."
                    ),
                    notification_type="interaction",
                    target_role="customer",
                    allow_duplicate=False
                )

            liked = False

        else:
            ReviewLike.objects.create(review=review, user=user)
            owner.points_balance = (owner.points_balance or 0) + 1
            owner.save(update_fields=['points_balance'])

            if notify_owner:
                send_notification(
                    user=owner,
                    title="Comment liked",
                    message=(
                        f"Your comment received a new interaction. "
                        f"You earned 1 point. Total: {owner.points_balance}."
                    ),
                    notification_type="interaction",
                    target_role="customer",
                    allow_duplicate=False
                )

            liked = True

    return JsonResponse({
        'success': True,
        'liked': liked,
        'likes_count': review.likes.count(),
        'owner_points': owner.points_balance,
    })


#search function
def search_products(request):
    
    query = request.GET.get("q", "").strip()
    
    if len(query) > 100:
        query = query[:100]


    products = Product.objects.available().prefetch_related(
        "variants",
        "images",
        "categories"
    )

    if query:
        products = products.filter(
            Q(name__icontains=query)
        ).distinct()

    product_data = []

    for product in products:
        data = get_product_display_data(product, with_timer=True)
        if not data:
            continue

        product_data.append({
            "id": product.id,
            "name": product.name,
            "price": data["price"],
            "discounted_price": data["discounted_price"],
            "has_sale": data["has_sale"],
            "sale_end": data["sale_end"],
            "image": data["image"],
        })

    context = {
        "products": product_data,
        "query": query,
        "results_count": len(product_data),
    }

    return render(request, "products/search_results.html", context)
