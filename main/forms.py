from django import forms

class NewsletterForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={
        'placeholder': 'Enter your Email address',
        'class': 'newsletter-input'
    }))
