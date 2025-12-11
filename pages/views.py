from django.shortcuts import render, redirect
#from .models import Customer
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import authenticate, login as auth_login

#from django.core.exceptions import ObjectDoesNotExist
#from django.utils.http import urlsafe_base64_decode
#from django.utils.encoding import force_str
#from django.contrib.auth.tokens import default_token_generator
#from django.contrib.auth.hashers import check_password
#from django.contrib.auth.hashers import make_password



User = get_user_model()

############################################################
def home(request):
    return render(request, "pages/home.html")

############################################################
def about_us(request):
    return render(request, "pages/about_us.html")

############################################################
<<<<<<< HEAD
def FAQ(request):
    return render(request, "pages/FAQ.html")
=======
def customer_service(request):
    return render(request, "pages/customer_service.html")
>>>>>>> origin/main

############################################################
