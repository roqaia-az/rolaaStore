from .models import NewsletterSubscriber


def newsletter_context(request):
    """Provide `subscriber` and `subscriber_email` for templates (used by footer).

    Priority: logged-in user email, then `newsletter_email` cookie for anonymous users.
    """
    subscriber = None
    subscriber_email = None

    if request.user.is_authenticated:
        subscriber_email = getattr(request.user, 'email', None)
    else:
        subscriber_email = request.COOKIES.get('newsletter_email')

    if subscriber_email:
        try:
            subscriber = NewsletterSubscriber.objects.get(email=subscriber_email, is_active=True)
        except NewsletterSubscriber.DoesNotExist:
            subscriber = None

    return {
        'subscriber': subscriber,
        'subscriber_email': subscriber_email,
    }
