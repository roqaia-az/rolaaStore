from django.db import models
from django.conf import settings
from decimal import Decimal
from django.utils import timezone
from django.core.validators import MinValueValidator
from django.db.models import Q


class Category(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, null=True, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ProductQuerySet(models.QuerySet):
    def available(self):
        return self.filter(
            variants__stock__gt=0
        ).distinct()


class Product(models.Model):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    categories = models.ManyToManyField(Category, related_name="products", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ProductQuerySet.as_manager()   # ⭐ هذا السطر

    def __str__(self):
        return self.name


class Size(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class Scent(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey("Product", related_name="images", on_delete=models.CASCADE)
    image = models.ImageField(upload_to="products/")
    order_index = models.PositiveIntegerField(default=0)
    alt_text = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order_index", "-created_at"]

    def __str__(self):
        return f"Image {self.id} for {self.product.name}"


class ProductVariant(models.Model):
    product = models.ForeignKey("Product", related_name="variants", on_delete=models.CASCADE)
    size = models.ForeignKey("Size", related_name="variants", on_delete=models.SET_NULL, null=True, blank=True)
    scent = models.ForeignKey("Scent", related_name="variants", on_delete=models.SET_NULL, null=True, blank=True)
    default_image = models.ForeignKey("ProductImage", related_name="+", on_delete=models.SET_NULL, null=True, blank=True)
    sku = models.CharField(max_length=64, blank=True, null=True)#مستقبلا اخليه unique = true بس الان خلاص عشان اللي قدهم في قاعدة البيانات
    price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.01"), validators=[MinValueValidator(Decimal("0.01"))])
    stock = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    is_available_for_points = models.BooleanField(default=False)
    points_required = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(price__gt=0), name="variant_price_gt_0"),
            models.CheckConstraint(check=Q(stock__gte=0), name="variant_stock_gte_0"),

            # ✅ 1) ممنوع أكثر من Variant "بدون size و scent" لنفس المنتج
            models.UniqueConstraint(
                fields=["product"],
                condition=Q(size__isnull=True, scent__isnull=True),
                name="uniq_product_single_plain_variant",
            ),

            # ✅ 2) إذا scent فاضي و size موجود: ممنوع تكرار نفس size لنفس المنتج
            models.UniqueConstraint(
                fields=["product", "size"],
                condition=Q(scent__isnull=True, size__isnull=False),
                name="uniq_product_size_when_scent_null",
            ),

            # ✅ 3) إذا size فاضي و scent موجود: ممنوع تكرار نفس scent لنفس المنتج
            models.UniqueConstraint(
                fields=["product", "scent"],
                condition=Q(size__isnull=True, scent__isnull=False),
                name="uniq_product_scent_when_size_null",
            ),

            # ✅ 4) إذا الاثنين موجودين: ممنوع تكرار نفس (size + scent) لنفس المنتج
            models.UniqueConstraint(
                fields=["product", "size", "scent"],
                condition=Q(size__isnull=False, scent__isnull=False),
                name="uniq_product_size_scent_when_both_set",
            ),
        ]

        
    def __str__(self):
        parts = [self.product.name]
        if self.size: parts.append(str(self.size))
        if self.scent: parts.append(str(self.scent))
        return " / ".join(parts)
    def get_active_sale(self):
        """
        Returns active ProductSale object if exists, else None
        """
        now = timezone.now()
        ps = self.product_sales.filter(
            models.Q(start_time__lte=now) | models.Q(start_time__isnull=True),
            models.Q(end_time__gte=now) | models.Q(end_time__isnull=True),
        ).first()

        # إذا في خصم عام داخل Sale الأساسي ونفسه active
        if ps:
            return ps

        return None

    def get_discounted_price(self):
        ps = self.get_active_sale()
        if ps:
            # لو للمنتج نسبة خاصة
            discount = ps.discount_percentage or ps.sale.discount_percentage
            return self.price - (self.price * discount / 100)
        return self.price

    def get_sale_expiry(self):
        """return datetime when sale ends or None"""
        ps = self.get_active_sale()
        if not ps:
            return None
        return ps.end_time or ps.sale.end_time
    


class Material(models.Model):
    name = models.CharField(max_length=255)
    sku = models.CharField(max_length=100, blank=True, null=True)
    unit = models.CharField(max_length=50, default="unit")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class ProductMaterial(models.Model):
    product_variant = models.ForeignKey("ProductVariant", related_name="materials", on_delete=models.CASCADE)
    material = models.ForeignKey("Material", related_name="product_materials", on_delete=models.CASCADE)
    quantity_required_per_unit = models.DecimalField(max_digits=10, decimal_places=3, default=Decimal("0.000"))

    class Meta:
        unique_together = ("product_variant", "material")

    def __str__(self):
        return f"{self.quantity_required_per_unit} x {self.material.name} for {self.product_variant}"


class Sale(models.Model):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    discount_percentage = models.DecimalField(max_digits=5, decimal_places=2, help_text="Overall default discount percentage")

    def __str__(self):
        return self.name


class ProductSale(models.Model):
    sale = models.ForeignKey("Sale", related_name="product_sales", on_delete=models.CASCADE)
    product_variant = models.ForeignKey("ProductVariant", related_name="product_sales", on_delete=models.CASCADE)
    discount_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    start_time = models.DateTimeField(null=True, blank=True)
    end_time = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("sale", "product_variant")

    def is_active(self):
        """
        Return True if the sale is currently active based on start/end time.
        Falls back to parent Sale time if variant time not set.
        """
        now = timezone.now()

        # إذا تم تحديد أوقات خاصة لهذا المنتج
        start = self.start_time or self.sale.start_time
        end = self.end_time or self.sale.end_time

        return start <= now <= end
    
    def __str__(self):
        return f"{self.sale.name} -> {self.product_variant}"


class Review(models.Model):
    product = models.ForeignKey("Product", related_name="reviews", on_delete=models.CASCADE)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="reviews", on_delete=models.CASCADE)
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def likes_count(self):
        return self.likes.count()

    def __str__(self):
        return f"Review by {self.customer} on {self.product}"


class ReviewLike(models.Model):
    review = models.ForeignKey("Review", related_name="likes", on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="review_likes", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("review", "user")

    def __str__(self):
        return f"{self.user} likes review {self.review_id}"