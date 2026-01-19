from django.contrib import admin
from django.utils import timezone
from decimal import Decimal
from django.contrib import messages

from .models import (
    Order,
    OrderItem,
    Payment,
    Cart,
    CartItem,
    Wishlist,
    WishlistItem,
    Shipment,
    DeliveryFee,
)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("product_variant", "name", "price", "quantity", "paid_with_points", "points_cost")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id", "user", "user_blacklisted", "cancel_reason", "status",
        "total_price", "total_points_used", "created_at", "canceled_at"
    )
    list_filter = ("status", "created_at", "user__is_blacklisted")
    search_fields = ("id", "user__email", "user__username", "phone_number")
    inlines = [OrderItemInline]
    readonly_fields = ("created_at", "canceled_at", "qr_token")

    @admin.display(boolean=True, description="Blacklisted")
    def user_blacklisted(self, obj):
        return bool(getattr(obj.user, "is_blacklisted", False))

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("user").order_by("-created_at")


# -------- Refund Actions --------
@admin.action(description="Mark selected refunds as PROCESSED")
def mark_refunds_processed(modeladmin, request, queryset):
    now = timezone.now()

    for p in queryset:
        if p.refund_status != "pending":
            continue

        # لازم Transaction ID
        if not (p.refund_transaction_id or "").strip():
            messages.error(request, f"Payment #{p.id}: Missing refund_transaction_id. Add it first.")
            continue

        # لازم Proof
        if not p.refund_proof:
            messages.error(request, f"Payment #{p.id}: Missing refund_proof file. Upload proof first.")
            continue

        p.refund_status = "processed"
        p.refund_processed_at = now
        p.refund_processed_by = request.user

        p.refund_note = (p.refund_note or "") + f"\n[{now:%Y-%m-%d %H:%M}] Refund processed by {request.user}."
        p.save(update_fields=[
            "refund_status", "refund_processed_at", "refund_processed_by", "refund_note"
        ])

    messages.success(request, "Done. Processed refunds only when transaction id + proof were provided.")


@admin.action(description="Mark selected refunds as REJECTED")
def mark_refunds_rejected(modeladmin, request, queryset):
    now = timezone.now()
    for p in queryset:
        if p.refund_status != "pending":
            continue

        p.refund_status = "rejected"
        p.refund_processed_at = now
        p.refund_processed_by = request.user
        p.refund_note = (p.refund_note or "") + f"\n[{now:%Y-%m-%d %H:%M}] Refund marked rejected by admin."
        p.save(update_fields=[
            "refund_status", "refund_processed_at", "refund_processed_by", "refund_note"
        ])


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id", "order", "user", "user_blacklisted",
        "method", "status", "amount",
        "refund_status", "refund_amount", "refund_fee",
        "refund_requested_at", "refund_processed_at",
        "refund_proof", "refund_transaction_id",
    )
    list_filter = ("method", "status", "refund_status", "created_at", "user__is_blacklisted")
    search_fields = ("id", "order__id", "user__email", "user__username")
    actions = [mark_refunds_processed, mark_refunds_rejected]

    # editable من القائمة (اختياري)
    list_editable = ("refund_transaction_id",)

    readonly_fields = (
        "created_at",
        "refund_status", "refund_amount", "refund_fee",
        "refund_requested_at", "refund_processed_at",
        "refund_processed_by",
        "refund_details_submitted", "refund_details_submitted_at",
    )

    @admin.display(boolean=True, description="Blacklisted")
    def user_blacklisted(self, obj):
        return bool(getattr(obj.user, "is_blacklisted", False))

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("order", "user")

    @staticmethod
    def _calc_refund_fee(amount: Decimal) -> Decimal:
        fee = max(Decimal("10.00"), (amount * Decimal("0.01")).quantize(Decimal("0.01")))
        return min(fee, Decimal("30.00"))

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)

        if obj.method == "bank_transfer" and obj.status == "verified" and obj.order:
            if obj.order.status == "canceled" and obj.refund_status == "":
                fee = self._calc_refund_fee(obj.amount)
                refund_amount = obj.amount - fee
                if refund_amount < 0:
                    refund_amount = Decimal("0.00")

                obj.refund_status = "pending"
                obj.refund_fee = fee
                obj.refund_amount = refund_amount
                obj.refund_requested_at = timezone.now()

                if not obj.refund_note:
                    obj.refund_note = "Refund pending. Customer should provide bank account details."

                obj.save(update_fields=[
                    "refund_status", "refund_fee", "refund_amount",
                    "refund_requested_at", "refund_note"
                ])

    def get_readonly_fields(self, request, obj=None):
        ro = list(super().get_readonly_fields(request, obj))
        if obj and obj.refund_details_submitted:
            ro.append("refund_note")  # يقفل بعد إرسال العميل
        return ro



admin.site.register(OrderItem)
admin.site.register(Cart)
admin.site.register(CartItem)
admin.site.register(Wishlist)
admin.site.register(WishlistItem)
admin.site.register(Shipment)
admin.site.register(DeliveryFee)
