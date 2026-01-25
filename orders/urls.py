from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('', views.orders_list, name='orders_list'),
    path("cart/", views.cart_view, name="cart"),
    path("checkout/", views.checkout_view, name="checkout"),
    path("add-to-cart/", views.add_to_cart, name="add_to_cart"),
    path("cart/update/", views.update_cart_item, name="update_cart_item"),
    path("cart/remove/", views.remove_cart_item, name="remove_cart_item"),
    path("<int:order_id>/", views.order_detail, name="order_detail"),
    path("<int:order_id>/add-review/", views.add_review, name="add_review"),
    path("place-order/", views.place_order, name="place_order"),
    path("wishlist/", views.wishlist_view, name="wishlist"),
    path("wishlist/toggle/", views.toggle_wishlist, name="toggle_wishlist"),
    path("<int:order_id>/cancel/", views.cancel_order, name="cancel_order"),
    path("<int:order_id>/refund-details/", views.submit_refund_details, name="submit_refund_details"),
    path("confirm-delivery/<uuid:token>/", views.confirm_delivery, name="confirm_delivery"),

]
