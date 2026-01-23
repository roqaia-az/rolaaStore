from django import template
from django.utils import timezone

register = template.Library()

@register.filter
def time_ago(value):
    if not value:
        return ""

    now = timezone.localtime(timezone.now())
    value = timezone.localtime(value)

    diff = now - value

    if diff.days == 0:
        hours = diff.seconds // 3600
        if hours > 0:
            return f"{hours}h"
        minutes = diff.seconds // 60
        return f"{minutes}m"

    if diff.days < 7:
        return f"{diff.days}d"

    if diff.days < 30:
        return f"{diff.days // 7}w"

    if diff.days < 365:
        return f"{diff.days // 30}m"

    return f"{diff.days // 365}y"
