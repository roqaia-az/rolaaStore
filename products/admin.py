from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone


from .models import (
    Category,
    Size,
    Scent,
    Product,
    ProductImage,
    ProductVariant,
    Sale,
    ProductSale,
    Review,
    ReviewLike,
)

# ===============================
# Inlines
# ===============================

# عرض صور المنتج داخل صفحة المنتج
class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    readonly_fields = ("image_preview",)
    fields = ("image", "order_index", "image_preview")

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="max-height: 100px; border-radius: 6px;" />',
                obj.image.url
            )
        return "—"

    image_preview.short_description = "Preview"


# إضافة خصائص المنتج (حجم / رائحة / سعر) داخل صفحة المنتج
class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1


# ربط المنتجات بالعروض من داخل صفحة العرض
class ProductSaleInline(admin.TabularInline):
    model = ProductSale
    extra = 1
    fields = ("product_variant",)
    autocomplete_fields = ("product_variant",)



# ===============================
# ModelAdmin
# ===============================

# إدارة التصنيفات

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


# إدارة الأحجام
@admin.register(Size)
class SizeAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)


# إدارة الروائح
@admin.register(Scent)
class ScentAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)


# إدارة المنتجات (الأساس)
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "created_at")
    search_fields = ("name",)
    list_filter = ("categories",)
    filter_horizontal = ("categories",)
    inlines = [ProductImageInline, ProductVariantInline]


# إدارة صور المنتجات بشكل منفصل
@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "order_index", "image_preview")
    search_fields = ("product__name",)
    readonly_fields = ("image_preview",)

    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="max-height: 100px; border-radius: 6px;" />',
                obj.image.url
            )
        return "—"

    image_preview.short_description = "Preview"


# إدارة خصائص المنتجات (Variants)
@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "size", "scent", "price", "created_at")
    search_fields = (
        "product__name",
        "size__name",
        "scent__name",
    )
    list_filter = ("size", "scent")


# إدارة العروض
@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "start_time",
        "end_time",
        "discount_percentage",
        "is_active_display",
    )
    search_fields = ("name",)
    list_filter = ("start_time", "end_time")
    inlines = [ProductSaleInline]

    def is_active_display(self, obj):
        return obj.is_active()

    is_active_display.boolean = True
    is_active_display.short_description = "Active"



# ربط العروض بمنتجات محددة
@admin.register(ProductSale)
class ProductSaleAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "sale",
        "product_variant",
        "sale_discount",
        "sale_start",
        "sale_end",
        "is_active_display",
    )
    search_fields = (
        "sale__name",
        "product_variant__product__name",
    )
    list_filter = ("sale",)

    autocomplete_fields = ("sale", "product_variant")

    def is_active_display(self, obj):
        return obj.is_active()
    is_active_display.boolean = True
    is_active_display.short_description = "Active"

    def sale_discount(self, obj):
        return obj.sale.discount_percentage
    sale_discount.short_description = "Discount %"

    def sale_start(self, obj):
        return obj.sale.start_time
    sale_start.short_description = "Start"

    def sale_end(self, obj):
        return obj.sale.end_time
    sale_end.short_description = "End"



# إدارة التقييمات
@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "product",
        "user_name",
        "created_at",
        "likes_count",
    )
    search_fields = (
        "product__name",
        "user__full_name",
        "comment",
    )
    list_filter = ("product", "created_at")

    def user_name(self, obj):
        return obj.customer.full_name  ##it was: return obj.user.full_name  if an error appears later then write it back as it was

    user_name.short_description = "User"


# إدارة إعجابات التقييمات
@admin.register(ReviewLike)
class ReviewLikeAdmin(admin.ModelAdmin):
    list_display = ("id", "review", "user", "created_at")
    search_fields = (
        "review__comment",
        "user__username",
    )
    list_filter = ("review",)
