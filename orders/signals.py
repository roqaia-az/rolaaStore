from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from .models import Order, Payment
from notifications.utils import send_notification


@receiver(pre_save, sender=Order)
def order_status_changed(sender, instance, **kwargs):
    """
    Send notification when order status changes
    """

    if not instance.pk:
        # Order is being created (already handled)
        return

    try:
        old_order = Order.objects.get(pk=instance.pk)
    except Order.DoesNotExist:
        return

    # If status didn't change → do nothing
    if old_order.status == instance.status:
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
