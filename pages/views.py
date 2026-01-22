from django.shortcuts import render, redirect
#from .models import Customer
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import authenticate, login as auth_login

#from django.core.exceptions import ObjectDoesNotExist
#from django.utils.http import urlsafe_base64_decode
#from django.utils.encoding import force_str
#from django.contrib.auth.tokens import default_token_generator
#from django.contrib.auth.hashers import check_password
#from django.contrib.auth.hashers import make_password

from products.models import ProductSale, Category, Product, ProductVariant
from django.utils import timezone
from django.db.models import Q, Min, F, Case, When, DateTimeField, Count
import random
from products.utils.product_helpers import get_product_display_data




User = get_user_model()

############################################################
def home(request):
    now = timezone.now()

    # ProductSales النشطة حاليا
    flash_sales = (
        ProductSale.objects
        .select_related("product_variant", "sale", "product_variant__product")
        .filter(
            Q(
                start_time__lte=now,
                end_time__gte=now
            )
            |
            Q(
                start_time__isnull=True,
                end_time__isnull=True,
                sale__start_time__lte=now,
                sale__end_time__gte=now
            ),
            product_variant__stock__gt=0   # 🔥 أهم سطر
        )
    )

    # 🔥 NEW — نحسب أقرب وقت انتهاء فعلاً
    next_end_time = (
        flash_sales
        .annotate(
            effective_end=Case(
                When(end_time__isnull=False, then=F('end_time')),
                default=F('sale__end_time'),
                output_field=DateTimeField()
            )
        )
        .aggregate(Min('effective_end'))
        ['effective_end__min']
    )


    # حضّر البيانات للتمبلت
    flash_sale_products = []

    for ps in flash_sales:
        variant = ps.product_variant
        product = variant.product

        if variant.stock <= 0:
            continue   # 🛡️ حماية إضافية

        image = (
            variant.default_image.image.url
            if variant.default_image
            else product.images.first().image.url
            if product.images.first()
            else None
        )

        # خصم المنتج (لو خاص به) وإلا حق السيل العام
        discount = ps.discount_percentage or ps.sale.discount_percentage

        discounted_price = variant.price - (variant.price * discount / 100)

        flash_sale_products.append({
            "name": product.name,
            "image": image,
            "price": variant.price,
            "discounted_price": discounted_price,
            "discount": discount,
            "product_variant": variant,
            "product": product,
        })


    # 🟣 NEW: Categories ديناميكية – نفس ترتيب الموجود حاليا
    wanted = [
        "Skincare","Body","Hair","Perfumes","Eyelashes","Lips",
        "Men","Treatments","Gifts","Mini","Nails","Pedicure"
    ]
    '''
    categories = Category.objects.filter(name__in=wanted)


    # 🖼️ الصور اللي تشتغلي بها الآن (ثابتة)
    images = [
        "images/creams.jpg",
        "images/Dry_oil_vanilla.jpg",
        "images/cleanningBalm.jpg",
        "images/ShowerGels.jpg",
        "images/eyelashes.jpg",
        "images/LipBalm.jpg",
        "images/men.jpg",
        "images/serum2.jpg",
        "images/gifts.jpg",
        "images/HandGel.jpg",
        "NeilSerum.jpg",
        "images/pedicure.jpg",
    ]

    categories_with_images = zip(categories, images)
        
'''

    for_you_products = []

    latest_products = (
        Product.objects.available()
        .prefetch_related("variants", "images")
        .order_by("-created_at")[:12]
    )

    for product in latest_products:
        data = get_product_display_data(product)
        if data:
            for_you_products.append(data)


    context = {
        "flash_sale_products": flash_sale_products,
        "next_end_time": next_end_time,   # 🔥 NEW مهم للعداد
        "for_you_products": for_you_products,
       # "categories_with_images": categories_with_images
    }
    if request.user.is_authenticated:
        context["unread_notifications_count"] = request.user.notifications.filter(is_read=False).count()
    else:
        context["unread_notifications_count"] = 0

    return render(request, "pages/home.html", context)



############################################################
def about_us(request):
    return render(request, "pages/about_us.html")

############################################################

def FAQ(request):
    return render(request, "pages/FAQ.html")

def customer_service(request):
    return render(request, "pages/customer_service.html")


############################################################
