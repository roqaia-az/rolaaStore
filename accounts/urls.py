from django.urls import path
from . import views

urlpatterns = [
    path('sign-up/', views.sign_up, name='sign_up'),
    path('login/', views.login, name='login'),
    path('forget-password/', views.forget_password, name='forget_password'),
    path('email-sent/', views.email_sent, name='email_sent'),
    path("reset-password/<uidb64>/<token>/", views.reset_password, name="reset_password"),
    path('password-changed/', views.password_changed, name='password_changed'),
    path('token-invalid/', views.token_invalid, name='token_invalid'),
    path('profile/', views.profile, name='profile'),
    path('logout/', views.logout_view, name='logout'),
    #path('', views.home, name='home'),
]
