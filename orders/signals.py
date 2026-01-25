from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from .models import Order, Payment
from notifications.utils import send_notification
from django.contrib.auth import get_user_model

User = get_user_model()

# ==================================================
# 🛒 New Order → Admin
# ==================================================
@receiver(post_save, sender=Order, dispatch_uid="orders_new_order_admin_notification")
def new_order_admin_notification(sender, instance, created, **kwargs):
    if not created:
        return
    admins = User.objects.filter(is_staff=True, is_active=True)
    for admin in admins:
        send_notification(
            user=admin,
            title=f"New Order #{instance.id}",
            message=f"A new order has been placed by "
                    f"{instance.user.get_full_name() or instance.user.email}.",
            notification_type="order",
            target_role="admin",
            order=instance
        )

# ==================================================
# 🧠 Capture old Order status
# ==================================================
@receiver(pre_save, sender=Order, dispatch_uid="orders_capture_old_order_status")
def capture_old_order_status(sender, instance, **kwargs):
    if not instance.pk:
        instance._old_status = None
        return
    try:
        old = Order.objects.only("status").get(pk=instance.pk)
        instance._old_status = old.status
    except Order.DoesNotExist:
        instance._old_status = None

# ==================================================
# 🔄 Order Status Changed → Customer + Admin
# ==================================================
@receiver(post_save, sender=Order, dispatch_uid="orders_order_status_changed")
def order_status_changed(sender, instance, created, **kwargs):
    if created:
        return
    old_status = getattr(instance, "_old_status", None)
    if old_status == instance.status:
        return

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

    # -------- Customer notification --------
    send_notification(
        user=instance.user,
        title=f"Order #{instance.id} Status Updated",
        message=message,
        notification_type="order",
        target_role="customer",
        order=instance
    )

    # -------- Admin notification on cancel --------
    if instance.status == "canceled":
        admins = User.objects.filter(is_staff=True, is_active=True)
        for admin in admins:
            send_notification(
                user=admin,
                title=f"Order #{instance.id} Canceled",
                message=f"The order #{instance.id} has been canceled.",
                notification_type="order",
                target_role="admin",
                order=instance
            )

# ==================================================
# 💳 Capture old Payment status
# ==================================================
@receiver(pre_save, sender=Payment, dispatch_uid="orders_capture_old_payment_status")
def capture_old_payment_status(sender, instance, **kwargs):
    if not instance.pk:
        instance._old_status = None
        return
    try:
        old = Payment.objects.only("status").get(pk=instance.pk)
        instance._old_status = old.status
    except Payment.DoesNotExist:
        instance._old_status = None

# ==================================================
# 💳 Payment Status Changed → Customer + Admin
# ==================================================
@receiver(post_save, sender=Payment, dispatch_uid="orders_payment_status_changed")
def payment_status_changed(sender, instance, created, **kwargs):
    if created:
        return
    old_status = getattr(instance, "_old_status", None)
    if old_status == instance.status:
        return

    # ---------------- Customer ----------------
    CUSTOMER_MESSAGES = {
        "verified": "Your payment has been successfully verified.",
        "rejected": "Your payment has been rejected."
    }

    customer_message = CUSTOMER_MESSAGES.get(instance.status)
    if customer_message:
        send_notification(
            user=instance.user,
            title=f"Payment #{instance.id} {instance.status.title()}",
            message=customer_message,
            notification_type="payment",
            target_role="customer",
            payment=instance,
            order=instance.order,   # ✅ هذا اللي ينهي View Deals
        )


    # ---------------- Admin (verified only, non-COD) ----------------
    if instance.status == "verified" and instance.method != "cod":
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
