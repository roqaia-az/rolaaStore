from .models import Notification

def send_notification(
    user,
    title,
    message,
    notification_type,
    target_role,
    order=None,
    payment=None,
    product_variant=None,
    allow_duplicate=False
):
    if not allow_duplicate:
        if Notification.objects.filter(
            user=user,
            title=title,
            notification_type=notification_type,
            order=order,
            payment=payment,
            product_variant=product_variant,
        ).exists():
            return

    Notification.objects.create(
        user=user,
        title=title,
        message=message,
        notification_type=notification_type,
        target_role=target_role,
        order=order,
        payment=payment,
        product_variant=product_variant,
    )
