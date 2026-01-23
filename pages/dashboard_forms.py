from django import forms
from django.contrib.auth import get_user_model
from accounts.models import UserFlagLog
from orders.models import Order, DeliveryFee
from products.models import Product, ProductVariant
from orders.models import Payment
from products.models import ProductImage, Category, Size, Scent
from products.models import Sale, ProductSale
from django.utils import timezone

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


class ProductEditForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "description", "categories"]  # زيدي أي حقول عندك

class VariantEditForm(forms.ModelForm):
    class Meta:
        model = ProductVariant
        fields = [
            "product", "size", "scent", "sku", "price", "stock", "description",
            "is_available_for_points", "points_required", "default_image"
        ]
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["points_required"].required = False

        is_points = False
        if self.data:
            is_points = self.data.get("is_available_for_points") in ("on", "true", "True", "1")
        else:
            is_points = bool(getattr(self.instance, "is_available_for_points", False))

        self.fields["points_required"].disabled = not is_points

    def clean(self):
        cleaned = super().clean()

        is_points = cleaned.get("is_available_for_points")
        points = cleaned.get("points_required")

        if is_points:
            if points in (None, ""):
                self.add_error("points_required", "Points required is mandatory when variant is available for points.")
            elif points <= 0:
                self.add_error("points_required", "Points required must be greater than 0.")
        else:
            cleaned["points_required"] = None

        product = cleaned.get("product")
        default_image = cleaned.get("default_image")

        # منع السعر/المخزون بالسالب حتى لو قبل المودل (زيادة أمان UX)
        price = cleaned.get("price")
        stock = cleaned.get("stock")
        if price is not None and price <= 0:
            self.add_error("price", "Price must be greater than 0.")
        if stock is not None and stock < 0:
            self.add_error("stock", "Stock cannot be negative.")

        if product:
            has_images = ProductImage.objects.filter(product=product).exists()
            if not has_images:
                self.add_error("default_image", "This product has no images yet. Add images first.")
            elif not default_image:
                self.add_error("default_image", "Default image is required.")
            elif default_image.product_id != product.id:
                self.add_error("default_image", "Selected image does not belong to this product.")

        size = cleaned.get("size")
        scent = cleaned.get("scent")

        if product:
            qs = ProductVariant.objects.filter(product=product)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)

            plain_exists = qs.filter(size__isnull=True, scent__isnull=True).exists()

            # إذا فيه variant بدون size/scent موجود سابقًا:
            # ممنوع إضافة أي variant إضافي (لازم أولاً تعديل الـ plain وإعطاؤه size أو scent)
            if plain_exists and not (size is None and scent is None):
                self.add_error(None, "This product already has a variant without size/scent. Edit it to set size or scent before adding more variants.")


            # حالة "بدون size و scent"
            if size is None and scent is None:
                if qs.filter(size__isnull=True, scent__isnull=True).exists():
                    self.add_error(None, "You already added a variant without size/scent for this product. Add size or scent for additional variants.")

            # منع تكرار نفس التركيبة
            if size is not None and scent is None:
                if qs.filter(size=size, scent__isnull=True).exists():
                    self.add_error(None, "A variant with the same size (and no scent) already exists for this product.")
            elif size is None and scent is not None:
                if qs.filter(size__isnull=True, scent=scent).exists():
                    self.add_error(None, "A variant with the same scent (and no size) already exists for this product.")
            elif size is not None and scent is not None:
                if qs.filter(size=size, scent=scent).exists():
                    self.add_error(None, "A variant with the same size and scent already exists for this product.")
        return cleaned


class ProductImageForm(forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = ["image", "order_index", "alt_text"]



class VariantCreateForm(forms.ModelForm):
    class Meta:
        model = ProductVariant
        fields = [
            "product", "size", "scent", "sku",
            "price", "stock", "description",
            "is_available_for_points", "points_required",
            "default_image",
        ]

    def __init__(self, *args, **kwargs):
        product_id = kwargs.pop("product_id", None)
        super().__init__(*args, **kwargs)

        # خليها مبدئياً مش required (بعدين نخليها required بشرط)
        self.fields["points_required"].required = False

        # (اختياري UX) خليها disabled بالبداية إذا checkbox غير مفعّل
        is_points = False
        if self.data:
            is_points = self.data.get("is_available_for_points") in ("on", "true", "True", "1")
        else:
            is_points = bool(self.initial.get("is_available_for_points")) or bool(getattr(self.instance, "is_available_for_points", False))

        self.fields["points_required"].disabled = not is_points


        # الافتراضي: لا تعرض أي صور إذا المنتج غير محدد
        self.fields["default_image"].queryset = ProductImage.objects.none()
        self.fields["default_image"].required = True

        # لو عندنا instance جاهزة (edit) أو initial أو GET
        if not product_id:
            # instance (في حالة edit)
            if self.instance and getattr(self.instance, "product_id", None):
                product_id = self.instance.product_id
            # initial
            elif self.initial.get("product"):
                product_id = self.initial.get("product")
            # POST data
            elif self.data.get("product"):
                product_id = self.data.get("product")

        if product_id:
            self.fields["default_image"].queryset = ProductImage.objects.filter(product_id=product_id).order_by(
                "order_index", "-created_at"
            )

    def clean(self):
        cleaned = super().clean()

        is_points = cleaned.get("is_available_for_points")
        points = cleaned.get("points_required")

        if is_points:
            if points in (None, ""):
                self.add_error("points_required", "Points required is mandatory when variant is available for points.")
            elif points <= 0:
                self.add_error("points_required", "Points required must be greater than 0.")
        else:
            # لو مش متاح بالنقاط: صفّر القيمة عشان ما تنحفظ بالغلط
            cleaned["points_required"] = None


        product = cleaned.get("product")
        default_image = cleaned.get("default_image")

        # منع السعر/المخزون بالسالب حتى لو قبل المودل (زيادة أمان UX)
        price = cleaned.get("price")
        stock = cleaned.get("stock")
        if price is not None and price <= 0:
            self.add_error("price", "Price must be greater than 0.")
        if stock is not None and stock < 0:
            self.add_error("stock", "Stock cannot be negative.")

        if product:
            has_images = ProductImage.objects.filter(product=product).exists()
            if not has_images:
                self.add_error("default_image", "This product has no images yet. Add images first.")
            elif not default_image:
                self.add_error("default_image", "Default image is required.")
            elif default_image.product_id != product.id:
                self.add_error("default_image", "Selected image does not belong to this product.")

        size = cleaned.get("size")
        scent = cleaned.get("scent")

        if product:
            qs = ProductVariant.objects.filter(product=product)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)

            plain_exists = qs.filter(size__isnull=True, scent__isnull=True).exists()

            # إذا فيه variant بدون size/scent موجود سابقًا:
            # ممنوع إضافة أي variant إضافي (لازم أولاً تعديل الـ plain وإعطاؤه size أو scent)
            if plain_exists and not (size is None and scent is None):
                self.add_error(None, "This product already has a variant without size/scent. Edit it to set size or scent before adding more variants.")


            # حالة "بدون size و scent"
            if size is None and scent is None:
                if qs.filter(size__isnull=True, scent__isnull=True).exists():
                    self.add_error(None, "You already added a variant without size/scent for this product. Add size or scent for additional variants.")

            # منع تكرار نفس التركيبة
            if size is not None and scent is None:
                if qs.filter(size=size, scent__isnull=True).exists():
                    self.add_error(None, "A variant with the same size (and no scent) already exists for this product.")
            elif size is None and scent is not None:
                if qs.filter(size__isnull=True, scent=scent).exists():
                    self.add_error(None, "A variant with the same scent (and no size) already exists for this product.")
            elif size is not None and scent is not None:
                if qs.filter(size=size, scent=scent).exists():
                    self.add_error(None, "A variant with the same size and scent already exists for this product.")
        return cleaned



class PaymentVerifyRejectForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["status"]  # pending/verified/rejected


class RefundAdminForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["refund_transaction_id", "refund_proof", "refund_note"]



class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "slug"]

class SizeForm(forms.ModelForm):
    class Meta:
        model = Size
        fields = ["name"]

class ScentForm(forms.ModelForm):
    class Meta:
        model = Scent
        fields = ["name"]



class DeliveryFeeForm(forms.ModelForm):
    class Meta:
        model = DeliveryFee
        fields = ["province_name", "fee"]

    def clean_fee(self):
        fee = self.cleaned_data["fee"]
        if fee <= 0:
            raise forms.ValidationError("Delivery fee must be greater than 0.")
        return fee




class SaleForm(forms.ModelForm):
    class Meta:
        model = Sale
        fields = ("name", "description", "start_time", "end_time", "discount_percentage", "is_paused")
        widgets = {
            "start_time": forms.DateTimeInput(
                attrs={
                    "type": "datetime-local",
                    "class": "form-control",
                    "title": "Choose the start date & time (local).",
                },
                format="%Y-%m-%dT%H:%M",
            ),
            "end_time": forms.DateTimeInput(
                attrs={
                    "type": "datetime-local",
                    "class": "form-control",
                    "title": "Choose the end date & time (must be after start).",
                },
                format="%Y-%m-%dT%H:%M",
            ),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "discount_percentage": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01", "max": "100"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # ✅ لو إنشاء جديد: خليه شغال افتراضيًا (مش Paused)
        if not self.instance or not self.instance.pk:
            if "is_paused" in self.fields:
                self.fields["is_paused"].initial = False

        # عشان edit يظهر datetime-local صح
        for f in ("start_time", "end_time"):
            if self.instance and getattr(self.instance, f):
                dt = timezone.localtime(getattr(self.instance, f))
                self.initial[f] = dt.strftime("%Y-%m-%dT%H:%M")

    def clean(self):
        cleaned = super().clean()
        # model.clean already does the rules; keep this in case you want extra UI messages
        return cleaned


class AddVariantsToSaleForm(forms.Form):
    variant_ids = forms.ModelMultipleChoiceField(
        queryset=ProductVariant.objects.select_related("product", "size", "scent").all(),
        widget=forms.CheckboxSelectMultiple,
        required=True,
    )