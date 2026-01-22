from .models import Notification

def send_notification(user=None, title="", message="", notification_type="system",
                      target_role="customer", order=None, shipment=None,
                      product_variant=None, material=None, payment=None):

    """
    دالة مرنة لإنشاء إشعار لأي حالة: طلب، شحنة، منتج، مواد أو نظام.
    إذا user=None والإشعار للإدارة، نقدر نستخدم target_role="admin".
    """
    Notification.objects.create(
        user=user,
        title=title,
        message=message,
        notification_type=notification_type,
        target_role=target_role,
        order=order,
        shipment=shipment,
        product_variant=product_variant,
        material=material,
        payment=payment
    )
