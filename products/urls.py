#4️⃣ urls.py (داخل app products)

from django.urls import path
from . import views

urlpatterns = [
    path("products/", views.product_list, name="products"),
    path("products/<int:product_id>/", views.product_detail, name="product_detail"),
    path("reviews/<int:review_id>/toggle-like/", views.toggle_review_like, name="toggle_review_like"),
    path("category/<slug:category_slug>/", views.product_list, name="category_products"),
    path("search/", views.search_products, name="search_products"),

    
]

