from django.utils import timezone

def get_product_display_data(product, with_timer=False):
    """
    Helper موحد لاختيار
      variant + حساب الخصم
    """

    variants = product.variants.filter(stock__gt=0)
    if not variants.exists():
        return None

    chosen_variant = None
    active_sale = None
    now = timezone.now()

    # 🔥 اختار variant عليه عرض إن وجد
    for v in variants:
        sale = v.get_active_sale()
        if sale:
            chosen_variant = v
            active_sale = sale
            break

    if not chosen_variant:
        chosen_variant = variants.first()

    # الصورة
    if chosen_variant.default_image:
        image = chosen_variant.default_image.image.url
    else:
        img = product.images.first()
        image = img.image.url if img else None

    has_sale = active_sale is not None
    discounted_price = (
        chosen_variant.get_discounted_price()
        if has_sale else None
    )

    sale_end = None

    if has_sale and with_timer:
        if active_sale.end_time:
            sale_end = active_sale.end_time
        else:
            sale_end = active_sale.sale.end_time

    return {
        "product": product,
        "variant": chosen_variant,
        "image": image,
        "price": chosen_variant.price,
        "discounted_price": discounted_price,
        "has_sale": has_sale,
        "sale_end": sale_end.isoformat() if sale_end else None,
    }
