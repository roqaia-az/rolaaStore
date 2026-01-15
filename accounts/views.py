from django.shortcuts import render, redirect
#from .models import Customer
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import authenticate, login as auth_login
from django.utils.http import urlsafe_base64_decode
from django.utils.encoding import force_str
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ObjectDoesNotExist
from django.core.mail import send_mail
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.urls import reverse
from django.contrib.auth import logout

#adding ratelimit to login view
from django_ratelimit.decorators import ratelimit
from main.views import ratelimit_error

#from django.contrib.auth.hashers import check_password


User = get_user_model()

########################
# SIGN UP
########################
@ratelimit(key='ip', rate='3/m', block=False)
def sign_up(request):
    
    if getattr(request, 'limited', False):
        return ratelimit_error(request)
    
    if request.method == "POST":
        full_name = request.POST.get("name")
        email = request.POST.get("email")
        password = request.POST.get("password")

        # check if email exists
        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already exists")
            return render(request, "accounts/sign_up.html")


        # create user
        user = User(
            full_name=full_name,
            email=email,
            username=email  # مهم لأن AbstractUser يحتاج username
        )
        user.set_password(password)
        user.save()

        return redirect("/")   # الصفحة الرئيسية بعد التسجيل

    return render(request, "accounts/sign_up.html")


########################
# LOGIN
########################
@ratelimit(key='ip', rate='5/m', block=False)
def login(request):
    
    if getattr(request, 'limited', False):
        return ratelimit_error(request)
    
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")
        
        # authenticate باستخدام username=email
        user = authenticate(request, username=email, password=password)

        if user is not None:
            auth_login(request, user)
            return redirect("/")
        else:
            messages.error(request, "Wrong email or password", extra_tags='login')
            return render(request, "accounts/login.html")
        
    return render(request, "accounts/login.html")

########################
# FORGET PASSWORD
########################
@ratelimit(key='ip', rate='3/m', block=False)
def forget_password(request):
    
    if getattr(request, 'limited', False):
        return ratelimit_error(request)
    
    if request.method == 'POST':
        email = request.POST.get('email')

        try:
            user = User.objects.get(email=email)
        except ObjectDoesNotExist:
            messages.error(request, "Email not found")
            return render(request, 'accounts/forget_password.html')

        # generate token and uid
        uidb64 = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)

        # build password reset URL
        reset_url = request.build_absolute_uri(
            reverse("reset_password", kwargs={"uidb64": uidb64, "token": token})
        )

        # send email
        send_mail(
            subject="Reset your password — Rola Store",
            message=f"Click the link below to reset your password:\n\n{reset_url}\n\nThis link is valid for one use.",
            from_email="your_email@gmail.com",
            recipient_list=[email],
            fail_silently=False,
        )

        return redirect("email_sent")

    return render(request, 'accounts/forget_password.html')

#def forget_password(request):
 #   return render(request, "accounts/email_sent.html")

########################
# EMAIL SENT NOTIFICATION
########################
def email_sent(request):
    return render(request, "accounts/email_sent.html")

########################
# RESET PASSWORD
########################
def reset_password(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    # تحقق من token
    if user is None or not default_token_generator.check_token(user, token):
        return render(request, "accounts/token_invalid.html")

    if request.method == "POST":
        password1 = request.POST.get("password")
        password2 = request.POST.get("confirm")

        if password1 != password2:
            messages.error(request, "Passwords do not match")
            return render(request, "accounts/reset_password.html")

        user.password = make_password(password1)
        user.save()
        return redirect("password_changed")

    return render(request, "accounts/reset_password.html")

########################
# PASSWORD CHANGED
########################
def password_changed(request):
    return render(request, "accounts/password_changed.html")

########################
# TOKEN INVALID
########################
def token_invalid(request):
    return render(request, "accounts/token_invalid.html")

########################
# Profile
########################
def profile(request):
    return render(request, 'accounts/profile.html')

########################
# log out
########################
def logout_view(request):
    logout(request)
    return redirect('home')