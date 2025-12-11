from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path("about/", views.about_us, name="about_us"),
<<<<<<< HEAD
    path("FAQ/", views.FAQ, name="FAQ"),
=======
    path("customer-service/", views.customer_service, name="customer_service"),
>>>>>>> origin/main
    #path('sign-up/', views.sign_up, name='sign_up'),
    #path('login/', views.login, name='login'),
    #path('forget-password/', views.forget_password, name='forget_password'),
    #path('email-sent/', views.email_sent, name='email_sent'),
    #path("set-password/<uidb64>/<token>/", views.reset_password, name="reset_password"),
    #path('password-changed/', views.password_changed, name='password_changed'),
    #path('token-invalid/', views.token_invalid, name='token_invalid'),
    #path('success/', views.success, name='success'),
]