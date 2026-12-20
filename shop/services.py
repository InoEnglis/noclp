from django.db import transaction
from wallet.services import InsufficientFunds, debit as debit_wallet
from .models import ShopItem, UserInventory
from django.db import models, transaction

class AlreadyOwned(Exception):
    pass

class OutOfStock(Exception):
    pass

def equip_item(user, item: ShopItem):
    if item.kind == ShopItem.Kind.BUBBLE_COLOR:
        hex_color = item.payload.get("hex")
        if hex_color and hasattr(user, "profile"):
            user.profile.chat_bubble_color = hex_color
            user.profile.save(update_fields=["chat_bubble_color"])


def buy_item(user, item_id, *, auto_equip: bool = True) -> UserInventory:
    with transaction.atomic():
        item = ShopItem.objects.select_for_update().get(pk=item_id, is_active=True)

        if UserInventory.objects.filter(user=user, item=item).exists():
            raise AlreadyOwned("You already own this item.")

        if item.stock is not None:
            if item.stock <= 0:
                raise OutOfStock("Sold out.")

        debit_wallet(
            user,
            item.price,
            reason="shop_purchase",
            reference_id=str(item.id),
            idempotency_key=f"shop:{user.pk}:{item.id}",
        )

        if item.stock is not None:
            item.stock = models.F("stock") - 1
            item.save(update_fields=["stock"])
            item.refresh_from_db(fields=["stock"])

        inv = UserInventory.objects.create(user=user, item=item)
        if auto_equip:
            equip_item(user, item)
        return inv