from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from .models import Order, Payment
from notifications.utils import send_notification
from django.contrib.auth import get_user_model
User = get_user_model()

# ------------------------------------------------
# 🛒 Admin Notification: New Order
# ------------------------------------------------
@receiver(post_save, sender=Order)
def new_order_admin_notification(sender, instance, created, **kwargs):
    if not created:
        return  # فقط عند إنشاء الطلب

    admins = User.objects.filter(is_staff=True, is_active=True)

    for admin in admins:
        send_notification(
            user=admin,
            title=f"New Order #{instance.id}",
            message=f"A new order has been placed by {instance.user.get_full_name() or instance.user.email}.",
            notification_type="order",
            target_role="admin",
            order=instance
        )



# ---------------------------
# Payment Verified → Admin only
# ---------------------------
@receiver(post_save, sender=Payment)
def verified_payment_admin_notification(sender, instance, created, **kwargs):
    # لا إشعار عند إنشاء الدفع
    if created:
        return

    # فقط إذا تم التحقق
    if instance.status != "verified":
        return

    # تجاهل الكاش
    if instance.method == "cod":
        return

    admins = User.objects.filter(is_staff=True, is_active=True)
    for admin in admins:
        send_notification(
            user=admin,
            title=f"Payment Verified #{instance.id}",
            message=(
                f"Payment verified successfully.\n"
                f"User: {instance.user.get_full_name() or instance.user.email}\n"
                f"Method: {instance.method}\n"
                f"Amount: {instance.amount}"
            ),
            notification_type="payment",
            target_role="admin",
            payment=instance
        )


@receiver(post_save, sender=Order)
def order_status_changed(sender, instance, created, **kwargs):
    if created:
        return  # الطلب جديد → لا إشعار هنا

    # جلب الحالة السابقة من قاعدة البيانات
    try:
        old_order = Order.objects.get(pk=instance.pk)
    except Order.DoesNotExist:
        old_order_status = None
    else:
        old_order_status = old_order.status

    if old_order_status == instance.status:
        return  # لم تتغير الحالة → لا إشعار

    STATUS_MESSAGES = {
        "confirmed": "Your order has been confirmed.",
        "processing": "Your order is now being processed.",
        "shipped": "Your order has been shipped.",
        "delivered": "Your order has been delivered.",
        "canceled": "Your order has been canceled."
    }

    message = STATUS_MESSAGES.get(instance.status)
    if not message:
        return

    # 🔹 تحقق من وجود إشعار Cancel مسبقًا
    if instance.status == "canceled":
        from notifications.models import Notification
        exists = Notification.objects.filter(
            user=instance.user,
            order=instance,
            title__icontains="Has Been Canceled"
        ).exists()
        if exists:
            return

        send_notification(
            user=instance.user,
            title=f"Your Order #{instance.id} Has Been Canceled",
            message="Your order has been successfully canceled.",
            notification_type="order",
            target_role="customer",
            order=instance
        )
    else:
        send_notification(
            user=instance.user,
            title=f"Order #{instance.id} Status Updated",
            message=message,
            notification_type="order",
            target_role="customer",
            order=instance
        )



# ------------------------
# Payment signal → post_save
# ------------------------
# orders/signals.py
@receiver(post_save, sender=Payment)
def payment_status_changed(sender, instance, created, **kwargs):
    if created:
        return

    STATUS_MESSAGES = {
        "verified": "Your payment has been successfully verified.",
        "rejected": "Your payment has been rejected."
    }

    message = STATUS_MESSAGES.get(instance.status)
    if not message:
        return

    send_notification(
        user=instance.user,
        title=f"Payment #{instance.id} {instance.status.title()}",
        message=message,
        notification_type="payment",
        target_role="customer",
        payment=instance   
        )
