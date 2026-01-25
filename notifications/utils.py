from .models import Notification
import logging

logger = logging.getLogger(__name__)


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
    try:
        logger.debug(
            "send_notification called: user=%s title=%s type=%s allow_duplicate=%s",
            getattr(user, 'id', None),
            title,
            notification_type,
            allow_duplicate,
        )
    except Exception:
        pass

    if not allow_duplicate:
        exists = Notification.objects.filter(
            user=user,
            title=title,
            notification_type=notification_type,
            order=order,
            payment=payment,
            product_variant=product_variant,
        ).exists()
        if exists:
            logger.debug(
                "send_notification skipped (duplicate): user=%s title=%s type=%s",
                getattr(user, 'id', None),
                title,
                notification_type,
            )
            return

    notif = Notification.objects.create(
        user=user,
        title=title,
        message=message,
        notification_type=notification_type,
        target_role=target_role,
        order=order,
        payment=payment,
        product_variant=product_variant,
    )
    logger.debug(
        "send_notification created: id=%s user=%s title=%s type=%s",
        getattr(notif, 'id', None),
        getattr(user, 'id', None),
        title,
        notification_type,
    )
    return notif
