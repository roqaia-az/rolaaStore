from django.contrib import admin
from .models import (
    Order,
    OrderItem,
    Payment,
    Cart,
    CartItem,
    Wishlist,
    WishlistItem,
    Shipment,
    DeliveryFee,
)

admin.site.register(Order)
admin.site.register(OrderItem)
admin.site.register(Payment)
admin.site.register(Cart)
admin.site.register(CartItem)
admin.site.register(Wishlist)
admin.site.register(WishlistItem)
admin.site.register(Shipment)
admin.site.register(DeliveryFee)
