from django.shortcuts import render, redirect


def header(request):
    return render(request, "main/header.html")

def footer(request):
    return render(request, "main/footer.html")


