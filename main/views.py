from django.shortcuts import render, redirect
from products.models import Category


def header(request):
    return render(request, "main/header.html")

def footer(request):
    return render(request, "main/footer.html")

def categories_page(request):
    return render(request, "main/categories.html")

def ratelimit_error(request, exception=None):
    return render(request, "main/error.html", status=429)
