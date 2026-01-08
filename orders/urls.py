from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    path('', views.orders_list, name='orders_list'),
    path("orders/<int:order_id>/", views.order_detail, name="order_detail"),
]
