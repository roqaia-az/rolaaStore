from django.urls import path
from . import views

urlpatterns = [
    path('header/', views.header, name='header'),
    path('footer/', views.footer, name='footer'),
    path("categories/", views.categories_page, name="categories"),
    path('newsletter/subscribe/', views.subscribe_newsletter, name='subscribe_newsletter'),
    path(
        "newsletter/unsubscribe/<int:subscriber_id>/<uuid:token>/",
        views.unsubscribe,
        name="unsubscribe_newsletter"
    ),
     path('profile/newsletter/', views.newsletter_profile, name='newsletter_profile'),

]
