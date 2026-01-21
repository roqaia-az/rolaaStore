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


]