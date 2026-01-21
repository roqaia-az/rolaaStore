from django import forms
from django.contrib.auth import get_user_model
from accounts.models import UserFlagLog
from orders.models import Order
from products.models import Product, ProductVariant
from orders.models import Payment

User = get_user_model()

class UserCreateForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput, required=True)

    class Meta:
        model = User
        fields = [
            "username", "email", "full_name",
            "first_name", "last_name",
            "is_active", "is_staff", "is_superuser",
            "points_balance",
            "last_phone_number",
            "last_address_city", "last_address_street", "last_address_house_number",
            "is_blacklisted", "is_order_blocked", "failed_cod_attempts",
        ]

    def save(self, commit=True):
        u = super().save(commit=False)
        u.set_password(self.cleaned_data["password"])
        if commit:
            u.save()
            self.save_m2m()
        return u


class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "username", "email", "full_name",
            "first_name", "last_name",
            "is_active", "is_staff", "is_superuser",
            "points_balance",
            "last_phone_number",
            "last_address_city", "last_address_street", "last_address_house_number",
            "is_blacklisted", "is_order_blocked", "failed_cod_attempts",
        ]


class UserFlagLogForm(forms.ModelForm):
    class Meta:
        model = UserFlagLog
        fields = ["action", "reason"]


class OrderUpdateForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = [
            "status",
            "phone_number", "city", "province", "address_details",
            "delivery_fee",
            "cancel_reason", "canceled_by",
            "total_points_used",
        ]


class StockUpdateForm(forms.ModelForm):
    class Meta:
        model = ProductVariant
        fields = ["stock"]


class ProductCreateForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "description", "categories"]


class VariantCreateForm(forms.ModelForm):
    class Meta:
        model = ProductVariant
        fields = [
            "product", "size", "scent", "sku",
            "price", "stock", "description",
            "is_available_for_points", "points_required",
            "default_image",
        ]



class PaymentVerifyRejectForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["status"]  # pending/verified/rejected


class RefundAdminForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["refund_transaction_id", "refund_proof", "refund_note"]
