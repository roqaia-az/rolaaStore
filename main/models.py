import uuid
from django.db import models

class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    is_active = models.BooleanField(default=True)
    token = models.UUIDField(default=uuid.uuid4, editable=False)  # 🔹 Token آمن
    created_at = models.DateTimeField(auto_now_add=True)
 