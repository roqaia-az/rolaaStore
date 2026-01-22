from django.urls import path
from . import views

app_name = "notifications"

urlpatterns = [
    # صفحة قائمة الإشعارات
    path("", views.notifications_list, name="list"),
    
    # API لإرجاع عدد الإشعارات غير المقروءة
    path("api/unread_count/", views.unread_count_api, name="unread_count_api"),
]
