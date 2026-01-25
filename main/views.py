from django.shortcuts import render, redirect, get_object_or_404
from products.models import Category

# newsletter imports
from django.core.mail import send_mail
from django.conf import settings
from .models import NewsletterSubscriber
from .forms import NewsletterForm
import logging

logger = logging.getLogger(__name__)


def subscribe_newsletter(request):
    if request.method == "POST":
        form = NewsletterForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            logger.info("subscribe_newsletter received email=%s", email)
            subscriber, created = NewsletterSubscriber.objects.get_or_create(email=email)
            logger.info("get_or_create returned id=%s created=%s is_active=%s", getattr(subscriber, 'id', None), created, getattr(subscriber, 'is_active', None))

            if not created:
                if subscriber.is_active:
                    # إذا مفعل بالفعل → set cookie so footer updates for anonymous users
                    response = render(request, "main/already_subscribed.html", {"email": email})
                    response.set_cookie('newsletter_email', email, max_age=60*60*24*365)
                    return response
                else:
                    # إذا موجود مسبقًا ولكن غير مفعل → نعيد تفعيله
                    subscriber.is_active = True
                    subscriber.save()
                    try:
                        logger.info("Sending re-activation email to %s", email)
                        result = send_mail(
                            "Subscription Confirmed",
                            "Welcome back! You are now subscribed again to Rola Newsletter.",
                            settings.DEFAULT_FROM_EMAIL,
                            [email],
                            fail_silently=False,
                        )
                        logger.info("send_mail result=%s", result)
                    except Exception as e:
                        logger.exception("Error sending re-activation email to %s: %s", email, e)
                    response = render(request, "main/subscribed_again.html", {"email": email})
                    response.set_cookie('newsletter_email', email, max_age=60*60*24*365)
                    return response

            # إذا جديد → إنشاء وتفعيل
            subscriber.is_active = True
            subscriber.save()

            # إرسال رسالة تأكيد
            try:
                logger.info("Sending new subscription email to %s", email)
                result = send_mail(
                    "Subscription Confirmed",
                    "Thank you for subscribing to Rola Newsletter!",
                    settings.DEFAULT_FROM_EMAIL,
                    [email],
                    fail_silently=False,
                )
                logger.info("send_mail result=%s", result)
            except Exception as e:
                logger.exception("Error sending subscription email to %s: %s", email, e)

            # set cookie so anonymous users see subscribed state in footer
            referer = request.META.get('HTTP_REFERER', '/')
            response = redirect(referer)
            response.set_cookie('newsletter_email', email, max_age=60*60*24*365)
            return response

    return redirect(request.META.get('HTTP_REFERER'))
def unsubscribe(request, subscriber_id, token):
    # token comes from <uuid:token> converter in URL; validate it matches stored token
    subscriber = get_object_or_404(NewsletterSubscriber, id=subscriber_id)

    # token may be a UUID instance or string; compare as strings
    if str(subscriber.token) != str(token):
        return render(request, "main/unsubscribed.html", {"message": "Invalid unsubscribe token."})

    if subscriber.is_active:
        subscriber.is_active = False
        subscriber.save()
        try:
            logger.info("Sending unsubscribe confirmation to %s", subscriber.email)
            result = send_mail(
                "You have unsubscribed",
                "You have successfully unsubscribed from Rola Newsletter. You will no longer receive emails.",
                settings.DEFAULT_FROM_EMAIL,
                [subscriber.email],
                fail_silently=False,
            )
            logger.info("send_mail result=%s", result)
        except Exception as e:
            logger.exception("Error sending unsubscribe email to %s: %s", subscriber.email, e)
        message = "You have successfully unsubscribed from the newsletter."
    else:
        message = "You were already unsubscribed."

    # clear cookie in rendered response is optional (client-side will keep until expiry)
    response = render(request, "main/unsubscribed.html", {"message": message})
    response.delete_cookie('newsletter_email')
    return response


from django.contrib.auth.decorators import login_required

@login_required
def newsletter_profile(request):
    user = request.user
    try:
        subscriber = NewsletterSubscriber.objects.get(user=user)
    except NewsletterSubscriber.DoesNotExist:
        subscriber = None  # يعني مش مشترك

    return render(request, "main/profile_newsletter.html", {"subscriber": subscriber})




def header(request):
    return render(request, "main/header.html")


def footer(request):
    # determine subscriber state for anonymous users via cookie
    subscriber = None
    subscriber_email = ''
    email = request.COOKIES.get('newsletter_email')
    if email:
        try:
            subscriber = NewsletterSubscriber.objects.filter(email=email, is_active=True).first()
            subscriber_email = email
        except Exception:
            subscriber = None

    return render(request, "main/footer.html", {"subscriber": subscriber, "subscriber_email": subscriber_email})


def categories_page(request):
    return render(request, "main/categories.html")


def ratelimit_error(request, exception=None):
    return render(request, "main/error.html", status=429)
