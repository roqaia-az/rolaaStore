"""
URL configuration for rolaaStore project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path("", include("accounts.urls")),  # 👈 هذا اللي كان ناقصك
    path("", include("main.urls")),
    path("", include("pages.urls")),
    path("", include("products.urls")),
    path("orders/", include("orders.urls")),
    path("notifications/", include("notifications.urls")),


]
# only for development use , we'll delete it in production
# ///////////////////////
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
# in production we will delete to here
# ////////////////////////
