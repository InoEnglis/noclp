import uuid
from django.conf import settings
from django.db import models


class ShopItem(models.Model):
    class Kind(models.TextChoices):
        BUBBLE_COLOR = "bubble_color", "Exclusive Chat Bubble Color"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=200, blank=True)
    kind = models.CharField(max_length=32, choices=Kind.choices, default=Kind.BUBBLE_COLOR)
    payload = models.JSONField(default=dict)         
    price = models.PositiveIntegerField()
    stock = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "price", "name"]

    def __str__(self):
        return f"{self.name} ({self.price} pts)"


class UserInventory(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="inventory"
    )
    item = models.ForeignKey(ShopItem, on_delete=models.CASCADE, related_name="owners")
    purchased_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "item"], name="unique_user_shop_item")
        ]