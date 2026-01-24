from django import forms
from django.contrib.auth import get_user_model
from accounts.models import UserFlagLog
from orders.models import Order, DeliveryFee
from products.models import Product, ProductVariant
from orders.models import Payment
from products.models import ProductImage, Category, Size, Scent
from products.models import Sale, ProductSale
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.contrib.auth.models import Group, Permission

User = get_user_model()

class UserCreateForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput, required=True)

    # ✅ Groups + Permissions
    groups = forms.ModelMultipleChoiceField(
        queryset=Group.objects.all(),
        required=False,
        widget=forms.SelectMultiple(attrs={"size": 6}),
        help_text="Assign role group(s) for staff users."
    )
    user_permissions = forms.ModelMultipleChoiceField(
        queryset=Permission.objects.all(),
        required=False,
        widget=forms.SelectMultiple(attrs={"size": 8}),
        help_text="(Optional) Add specific permissions. Prefer using Groups."
    )

    class Meta:
        model = User
        fields = [
            "username", "email", "full_name",
            "first_name", "last_name",
            "is_active", "is_staff", "is_superuser",

            # ✅ add these:
            "groups", "user_permissions",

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
    

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("is_staff"):
            cleaned["groups"] = Group.objects.none()
            cleaned["user_permissions"] = Permission.objects.none()
        return cleaned




class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "username", "email", "full_name",
            "first_name", "last_name",
            "is_active", "is_staff", "is_superuser",

            # ✅ add these:
            "groups", "user_permissions",

            "points_balance",
            "last_phone_number",
            "last_address_city", "last_address_street", "last_address_house_number",
            "is_blacklisted", "is_order_blocked", "failed_cod_attempts",
        ]
    
    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("is_staff"):
            cleaned["groups"] = Group.objects.none()
            cleaned["user_permissions"] = Permission.objects.none()
        return cleaned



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

    FINAL_STATUSES = {"delivered", "canceled"}
    LOCK_ADDRESS_AFTER = {"shipped", "delivered", "canceled"}  # بعد الشحن قفل العنوان + الرسوم

    # ترتيب الحالات (لمنع الرجوع للخلف)
    STATUS_RANK = {
        "pending": 10,
        "confirmed": 20,
        "processing": 30,
        "shipped": 40,
        "delivered": 50,
        # canceled خارج الرانك لأنه مسموح من أي مرحلة (قبل final)
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # ✅ النقاط ممنوع تعديلها دائمًا (حتى قبل الشحن)
        if "total_points_used" in self.fields:
            self.fields["total_points_used"].disabled = True

        # ✅ لو الطلب صار shipped أو أكثر: اقفل العنوان والرسوم (UX)
        if self.instance and self.instance.pk and self.instance.status in self.LOCK_ADDRESS_AFTER:
            for f in ("phone_number", "city", "province", "address_details", "delivery_fee"):
                if f in self.fields:
                    self.fields[f].disabled = True

        # ✅ لو Final: اقفل كل شيء (UX)
        if self.instance and self.instance.pk and self.instance.status in self.FINAL_STATUSES:
            for f in self.fields:
                self.fields[f].disabled = True

    def clean(self):
        cleaned = super().clean()

        if not self.instance or not self.instance.pk:
            return cleaned

        old_status = self.instance.status
        new_status = cleaned.get("status", old_status)

        # 1) FINAL = Read-only (Delivered / Canceled)
        if old_status in self.FINAL_STATUSES:
            if self.has_changed():
                raise ValidationError("This order is final (Delivered/Canceled) and cannot be edited.")
            return cleaned

        # 2) قفل points_used دائمًا (حتى لو أحد لعب بالـ POST)
        # (لو field disabled غالبًا ما يجي في cleaned_data، بس نخليها حماية)
        if "total_points_used" in self.changed_data:
            raise ValidationError({"total_points_used": "Points used cannot be modified."})

        # 3) قفل العنوان + delivery_fee بعد shipped
        if old_status in self.LOCK_ADDRESS_AFTER:
            locked_fields = {"phone_number", "city", "province", "address_details", "delivery_fee"}
            changed_locked = locked_fields.intersection(set(self.changed_data))
            if changed_locked:
                raise ValidationError("Address and delivery fee cannot be edited after shipping.")

        # 4) منع الرجوع للخلف (لكن اسمحي بـ cancel من أي مرحلة غير Final)
        if new_status != "canceled":
            old_rank = self.STATUS_RANK.get(old_status)
            new_rank = self.STATUS_RANK.get(new_status)
            if old_rank is not None and new_rank is not None and new_rank < old_rank:
                raise ValidationError({"status": "You cannot move the order status backwards."})

        # 5) Bank transfer: لازم payment verified قبل shipped/delivered
        # COD: مسموح delivered حتى لو pending (عشان QR confirmation)
        payment = getattr(self.instance, "payment", None)
        if payment and getattr(payment, "method", None) == "bank_transfer":
            if new_status in ("shipped", "delivered"):
                # عدلي "verified" حسب أسماء statuses عندك
                if getattr(payment, "status", None) != "verified":
                    raise ValidationError({"status": "Bank transfer orders cannot be shipped/delivered until payment is verified."})

        # 6) cancel_reason/canceled_by: ينعبي فقط لو الحالة canceled
        if new_status == "canceled":
            if not cleaned.get("cancel_reason"):
                raise ValidationError({"cancel_reason": "Cancel reason is required when canceling an order."})
            if not cleaned.get("canceled_by"):
                raise ValidationError({"canceled_by": "Canceled by is required when canceling an order."})
        else:
            # تنظيف بيانات الإلغاء لو مش canceled
            cleaned["cancel_reason"] = ""
            cleaned["canceled_by"] = None

        return cleaned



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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # لو اتقفل القرار (verified/rejected) → اقفل الحقل في ال UI
        if self.instance and self.instance.pk and self.instance.status in ("verified", "rejected"):
            self.fields["status"].disabled = True
            self.fields["status"].help_text = "This payment is finalized and cannot be changed."

    def clean_status(self):
        new_status = self.cleaned_data.get("status")
        inst = self.instance

        if not inst or not inst.pk:
            return new_status

        current = inst.status

        # ممنوع الرجوع لـ pending بعد ما تتأكد/تترفض
        if current in ("verified", "rejected") and new_status != current:
            raise ValidationError("Cannot change status after it becomes Verified or Rejected.")

        # لو كان pending: نسمح Verified/Rejected فقط (ونسمح pending→pending عادي)
        if current == "pending" and new_status not in ("pending", "verified", "rejected"):
            raise ValidationError("Invalid payment status.")

        return new_status


class RefundAdminForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["refund_transaction_id", "refund_proof", "refund_note"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # لو refund مش pending → اقفل الحقول في UI
        if self.instance and self.instance.pk and (self.instance.refund_status or "") != "pending":
            for f in self.fields.values():
                f.disabled = True

        # لو العميل قدّم بيانات الريفاند → اقفل refund_note (بيانات العميل ممنوع تعديلها)
        if self.instance and getattr(self.instance, "refund_details_submitted", False):
            if "refund_note" in self.fields:
                self.fields["refund_note"].disabled = True
                self.fields["refund_note"].help_text = "Customer-submitted refund details (locked)."


    def clean(self):
        cleaned = super().clean()
        inst = self.instance

        if not inst or not inst.pk:
            return cleaned

        # ممنوع تعديل بيانات refund بعد ما تخرج من pending
        if (inst.refund_status or "") != "pending":
            raise ValidationError("Refund is not pending. No edits are allowed.")

        # (اختياري لكن مهم) عند Mark processed لازم بيانات التحويل + proof
        tx = cleaned.get("refund_transaction_id")
        proof = cleaned.get("refund_proof")

        if not tx:
            self.add_error("refund_transaction_id", "Refund transaction ID is required.")

        # لو ما رفع proof جديد وما عنده واحد قديم → اجباري
        if not proof and not getattr(inst, "refund_proof", None):
            self.add_error("refund_proof", "Refund proof file is required.")

        if getattr(inst, "refund_details_submitted", False):
            if "refund_note" in self.changed_data:
                raise ValidationError({"refund_note": "Customer refund note is locked and cannot be edited."})


        return cleaned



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