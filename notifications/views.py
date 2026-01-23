from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.http import JsonResponse
from django.utils.timezone import now, timedelta
from .models import Notification


@login_required
def notifications_list(request):
    user = request.user

    # علّم غير المقروء كمقروء
    user.notifications.filter(is_read=False).update(is_read=True)

    user.notifications.filter(is_read=False).exclude(target_role="admin").update(is_read=True)
    
    notifications = user.notifications.exclude(target_role="admin").order_by("-created_at")


    today = now().date()
    yesterday = today - timedelta(days=1)
    last_7_days = today - timedelta(days=7)

    today_notifications = []
    yesterday_notifications = []
    last_7_days_notifications = []

    for n in notifications:
        created_date = n.created_at.date()
        if created_date == today:
            today_notifications.append(n)
        elif created_date == yesterday:
            yesterday_notifications.append(n)
        elif created_date >= last_7_days:
            last_7_days_notifications.append(n)

    context = {
        "today_notifications": today_notifications,
        "yesterday_notifications": yesterday_notifications,
        "last_7_days_notifications": last_7_days_notifications,
    }

    return render(request, "notifications/list.html", context)


@login_required
def unread_count_api(request):
    count = Notification.objects.filter(user=request.user, is_read=False).exclude(target_role="admin").count()
    return JsonResponse({"unread_count": count})
