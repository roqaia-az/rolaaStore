# products/signals.py
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from .models import Product, ProductVariant, Sale
from notifications.utils import send_notification
from django.contrib.auth import get_user_model
from notifications.models import Notification
from django.core.mail import send_mail
from django.conf import settings
from main.models import NewsletterSubscriber  # تأكد أن موديل المشتركين موجود


User = get_user_model()




#admins signals
LOW_STOCK_THRESHOLD = 5  # العدد الأدنى لتوليد إشعار

@receiver(post_save, sender=ProductVariant, dispatch_uid="products_low_stock_admin_notification")
def low_stock_admin_notification(sender, instance, **kwargs):
    # تحقق إذا الـ stock منخفض
    if instance.stock > LOW_STOCK_THRESHOLD:
        return  # ليس منخفض

    # تحقق إذا سبق وتم إرسال إشعار للـ admin لنفس الـ variant
    existing = Notification.objects.filter(
        product_variant=instance,
        target_role="admin",
        title__icontains="Low Stock"
    ).exists()
    if existing:
        return  # تم إرسال إشعار مسبق → لا تكرر

    admins = User.objects.filter(is_staff=True, is_active=True)
    for admin in admins:
        send_notification(
            user=admin,
            title=f"Low Stock Alert: {instance.product.name}",
            message=f"The variant (Size: {instance.size or '-'}, Scent: {instance.scent or '-'}) has low stock: {instance.stock} items remaining.",
            notification_type="inventory",
            target_role="admin",
            product_variant=instance
        )


# Capture previous stock before saving so we can detect restock (0 -> >0)
@receiver(pre_save, sender=ProductVariant, dispatch_uid="products_capture_previous_stock")
def capture_previous_stock(sender, instance, **kwargs):
    if not instance.pk:
        instance._previous_stock = None
        return
    try:
        prev = ProductVariant.objects.get(pk=instance.pk)
        instance._previous_stock = prev.stock
    except ProductVariant.DoesNotExist:
        instance._previous_stock = None


@receiver(post_save, sender=ProductVariant, dispatch_uid="products_restocked_notification")
def restocked_notification(sender, instance, created, **kwargs):
    # Only consider updates (not newly created variants)
    if created:
        return

    prev_stock = getattr(instance, '_previous_stock', None)
    # if previously zero and now greater than zero -> restocked
    if prev_stock is not None and prev_stock == 0 and (instance.stock or 0) > 0:
        subscribers = NewsletterSubscriber.objects.filter(is_active=True)
        for sub in subscribers:
            unsubscribe_url = f"http://127.0.0.1:8000/newsletter/unsubscribe/{sub.id}/{sub.token}/"
            message = (
                f"{instance.product.name} — a variant (Size: {instance.size or '-'}, Scent: {instance.scent or '-'}) is back in stock!\n\n"
                
            )

            send_mail(
                subject=f"{instance.product.name} is back in stock",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[sub.email],
                fail_silently=False,
            )

# ------------------------------------------------
# 🆕 إشعار منتج جديد أو Variant جديد (بدون تكرار)
# ------------------------------------------------
@receiver(post_save, sender=ProductVariant, dispatch_uid="products_product_and_variant_notification")
def product_and_variant_notification(sender, instance, created, **kwargs):
    if not created:
        return

    product = instance.product

    # 🔴 تحقق هل الـ Variant موجود مسبقًا
    variant_exists = ProductVariant.objects.filter(
        product=product,
        size=instance.size,
        scent=instance.scent
    ).exclude(id=instance.id).exists()

    if variant_exists:
        return  # ❌ Variant مكرر → لا إشعار

    # عدد الـ variants بعد الإضافة
    variants_count = ProductVariant.objects.filter(product=product).count()

    subscribers = NewsletterSubscriber.objects.filter(is_active=True)

    # 🆕 أول Variant → منتج جديد
    if variants_count == 1:
        subject = "🆕 New Product Added"
        base_message = f"{product.name} is now available in our store!"

    # 🎨 Variant جديد لمنتج موجود
    else:
        subject = "🎨 New Variant Available"
        base_message = f"{product.name} now has a new variant available!"
    for sub in subscribers:
        unsubscribe_url = f"http://127.0.0.1:8000/newsletter/unsubscribe/{sub.id}/{sub.token}/"
        message = (
            f"{base_message}\n\n"
            f"You are receiving this email because you subscribed to Rola Newsletter.\n\n"
            f"To unsubscribe click: {unsubscribe_url}"
        )

        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[sub.email],
            fail_silently=False,
        )


# ------------------------------------------------
# 🔥 إشعار Flash Sale
# ------------------------------------------------
@receiver(post_save, sender=Sale, dispatch_uid="products_new_flash_sale_notification")
def new_flash_sale_notification(sender, instance, created, **kwargs):
    if not created:
        return

    subscribers = NewsletterSubscriber.objects.filter(is_active=True)
    for sub in subscribers:
        unsubscribe_url = f"http://127.0.0.1:8000/newsletter/unsubscribe/{sub.id}/{sub.token}/"

        message = (
        f"{instance.name} is live now. Don't miss the deals!\n\n"
        f"You are receiving this email because you subscribed to Rola Newsletter.\n\n"
        f"To unsubscribe click: {unsubscribe_url}"
        )

        send_mail(
            subject="🔥 New Flash Sale!",
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[sub.email],
            fail_silently=False,
        )
