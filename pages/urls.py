from django.urls import path
from . import views
from . import dashboard_views

urlpatterns = [
    path('', views.home, name='home'),
    path("about/", views.about_us, name="about_us"),
    path("FAQ/", views.FAQ, name="FAQ"),
    path("customer-service/", views.customer_service, name="customer_service"),

    # --------------------
    # Dashboard (staff only)
    # --------------------
    path("dashboard/", dashboard_views.dashboard_home, name="dashboard_home"),
    path("dashboard/orders/", dashboard_views.dashboard_orders, name="dashboard_orders"),
    path("dashboard/inventory/", dashboard_views.dashboard_inventory, name="dashboard_inventory"),
    path("dashboard/reviews/", dashboard_views.dashboard_reviews, name="dashboard_reviews"),
    path("dashboard/notifications/", dashboard_views.dashboard_notifications, name="dashboard_notifications"),
    path("dashboard/notifications/<int:notif_id>/read/", dashboard_views.dashboard_notification_mark_read, name="dashboard_notification_mark_read"),
    path("dashboard/orders/<int:order_id>/", dashboard_views.dashboard_order_detail, name="dashboard_order_detail"),
    path("dashboard/orders/<int:order_id>/status/", dashboard_views.dashboard_order_update_status, name="dashboard_order_update_status"),

    path("dashboard/users/", dashboard_views.dashboard_users, name="dashboard_users"),
    path("dashboard/users/<int:user_id>/toggle-active/", dashboard_views.dashboard_user_toggle_active, name="dashboard_user_toggle_active"),
    path("dashboard/users/<int:user_id>/toggle-staff/", dashboard_views.dashboard_user_toggle_staff, name="dashboard_user_toggle_staff"),

    path("dashboard/reports/", dashboard_views.dashboard_reports, name="dashboard_reports"),

    # Users CRUD
    path("dashboard/users/new/", dashboard_views.dashboard_user_create, name="dashboard_user_create"),
    path("dashboard/users/<int:user_id>/edit/", dashboard_views.dashboard_user_edit, name="dashboard_user_edit"),
    path("dashboard/users/<int:user_id>/delete/", dashboard_views.dashboard_user_delete, name="dashboard_user_delete"),

    # Orders update full
    path("dashboard/orders/<int:order_id>/update/", dashboard_views.dashboard_order_update, name="dashboard_order_update"),

    # Inventory actions
    path("dashboard/variants/<int:variant_id>/stock/", dashboard_views.dashboard_variant_stock_update, name="dashboard_variant_stock_update"),
    path("dashboard/products/new/", dashboard_views.dashboard_product_create, name="dashboard_product_create"),
    path("dashboard/variants/new/", dashboard_views.dashboard_variant_create, name="dashboard_variant_create"),


    path("dashboard/payments/", dashboard_views.dashboard_payments, name="dashboard_payments"),
    path("dashboard/payments/<int:payment_id>/", dashboard_views.dashboard_payment_detail, name="dashboard_payment_detail"),
    path("dashboard/payments/<int:payment_id>/status/", dashboard_views.dashboard_payment_set_status, name="dashboard_payment_set_status"),
    path("dashboard/payments/<int:payment_id>/refund/processed/", dashboard_views.dashboard_refund_mark_processed, name="dashboard_refund_mark_processed"),
    path("dashboard/payments/<int:payment_id>/refund/rejected/", dashboard_views.dashboard_refund_mark_rejected, name="dashboard_refund_mark_rejected"),

    path("dashboard/products/<int:product_id>/images/", dashboard_views.dashboard_product_images, name="dashboard_product_images"),
    path("dashboard/images/<int:image_id>/delete/", dashboard_views.dashboard_product_image_delete, name="dashboard_product_image_delete"),
    path("dashboard/ajax/product-images/", dashboard_views.dashboard_ajax_product_images, name="dashboard_ajax_product_images"),

    path("dashboard/products/", dashboard_views.dashboard_products, name="dashboard_products"),
    path("dashboard/variants/", dashboard_views.dashboard_variants, name="dashboard_variants"),
    path("dashboard/products/<int:product_id>/", dashboard_views.dashboard_product_detail, name="dashboard_product_detail"),
    path("dashboard/products/<int:product_id>/edit/", dashboard_views.dashboard_product_edit, name="dashboard_product_edit"),
    path("dashboard/variants/<int:variant_id>/edit/", dashboard_views.dashboard_variant_edit, name="dashboard_variant_edit"),
    path("dashboard/variants/<int:variant_id>/delete/", dashboard_views.dashboard_variant_delete, name="dashboard_variant_delete"),

    path("dashboard/catalog/", dashboard_views.dashboard_catalog, name="dashboard_catalog"),
    path("dashboard/catalog/<str:kind>/<int:obj_id>/edit/", dashboard_views.dashboard_catalog_edit, name="dashboard_catalog_edit"),
    path("dashboard/catalog/<str:kind>/<int:obj_id>/delete/", dashboard_views.dashboard_catalog_delete, name="dashboard_catalog_delete"),

    path("dashboard/delivery-fees/", dashboard_views.dashboard_delivery_fees, name="dashboard_delivery_fees"),
    path("dashboard/delivery-fees/new/", dashboard_views.dashboard_delivery_fee_create, name="dashboard_delivery_fee_create"),
    path("dashboard/delivery-fees/<int:fee_id>/edit/", dashboard_views.dashboard_delivery_fee_edit, name="dashboard_delivery_fee_edit"),
    path("dashboard/delivery-fees/<int:fee_id>/delete/", dashboard_views.dashboard_delivery_fee_delete, name="dashboard_delivery_fee_delete"),

    path("dashboard/users/<int:user_id>/", dashboard_views.dashboard_user_detail, name="dashboard_user_detail"),
    path("dashboard/cart/item/<int:item_id>/delete/", dashboard_views.dashboard_cart_item_delete, name="dashboard_cart_item_delete"),
    path("dashboard/cart/<int:user_id>/clear/", dashboard_views.dashboard_cart_clear, name="dashboard_cart_clear"),

    path("dashboard/wishlist/item/<int:item_id>/delete/", dashboard_views.dashboard_wishlist_item_delete, name="dashboard_wishlist_item_delete"),
    path("dashboard/wishlist/<int:user_id>/clear/", dashboard_views.dashboard_wishlist_clear, name="dashboard_wishlist_clear"),

    path("sales/", dashboard_views.dashboard_sales, name="dashboard_sales"),
    path("sales/create/", dashboard_views.dashboard_sale_create, name="dashboard_sale_create"),
    path("sales/<int:sale_id>/", dashboard_views.dashboard_sale_detail, name="dashboard_sale_detail"),
    path("sales/<int:sale_id>/edit/", dashboard_views.dashboard_sale_edit, name="dashboard_sale_edit"),
    path("sales/<int:sale_id>/toggle-pause/", dashboard_views.dashboard_sale_toggle_pause, name="dashboard_sale_toggle_pause"),

    path("sales/<int:sale_id>/add-variants/", dashboard_views.dashboard_sale_add_variants, name="dashboard_sale_add_variants"),
    path("product-sale/<int:ps_id>/toggle-pause/", dashboard_views.dashboard_product_sale_toggle_pause, name="dashboard_product_sale_toggle_pause"),
    path("product-sale/<int:ps_id>/remove/", dashboard_views.dashboard_product_sale_remove, name="dashboard_product_sale_remove"),
    path('notifications/check/', dashboard_views.dashboard_check_notifications, name='dashboard_check_notifications'),

    path("dashboard/reports/data/", dashboard_views.dashboard_reports_data, name="dashboard_reports_data"),
    path("dashboard/reports/export/csv/", dashboard_views.dashboard_reports_export_csv, name="dashboard_reports_export_csv"),

]