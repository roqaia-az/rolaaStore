##views.py
#عرض كل المنتجات + أول Variant لكل منتج

from django.shortcuts import render
from .models import Product

def product_list(request):
    products = Product.objects.prefetch_related(
        "variants",
        "images",
        "categories"
    )

    # =====================
    # Query Params
    # =====================
    skin = request.GET.get("skin")
    gender = request.GET.get("gender")
    sort = request.GET.get("sort")

    if skin:
        products = products.filter(categories__slug=skin)

    if gender:
        products = products.filter(categories__slug=gender)

    products = products.distinct()

    product_data = []

    for product in products:
        variant = product.variants.first()
        image = product.images.first()

        if not variant:
            continue

        product_data.append({
            "id": product.id,
            "name": product.name,
            "description": product.description,
            "price": variant.price,
            "created_at": product.created_at,
            "image": image.image.url if image else None,
        })

    # =====================
    # Sorting
    # =====================
    if sort == "new":
        product_data.sort(key=lambda x: x["created_at"], reverse=True)
    elif sort == "price_low":
        product_data.sort(key=lambda x: x["price"])
    elif sort == "price_high":
        product_data.sort(key=lambda x: x["price"], reverse=True)

    context = {
        "products": product_data,
        "active_skin": skin,
        "active_gender": gender,
        "active_sort": sort,
    }

    return render(request, "products/products.html", context)
