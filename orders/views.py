from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Order


@login_required
def orders_list(request):
    status = request.GET.get('status', 'all')

    orders = Order.objects.filter(
        user=request.user
    ).order_by('-created_at')

    if status == 'on_the_way':
        orders = orders.filter(status='shipped')
    elif status != 'all':
        orders = orders.filter(status=status)

    context = {
        'orders': orders,
        'current_status': status,
    }
    return render(request, 'orders/orders_list.html', context)





def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.select_related("payment", "shipment")
        .prefetch_related("items__product_variant__product__images"),
        id=order_id
    )

    return render(request, "orders/order_detail.html", {
        "order": order
    })