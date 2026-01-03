from .models import Category

def categories_processor(request):
    return {
        "nav_categories": Category.objects.filter(
            products__variants__stock__gt=0
        ).distinct()
    }
