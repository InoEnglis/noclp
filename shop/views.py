from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from wallet.services import InsufficientFunds, get_or_create_wallet
from .models import ShopItem, UserInventory
from .services import AlreadyOwned, buy_item, equip_item


class ShopCatalogView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        wallet = get_or_create_wallet(request.user)
        owned_ids = set(
            UserInventory.objects.filter(user=request.user).values_list("item_id", flat=True)
        )
        equipped_color = getattr(getattr(request.user, "profile", None), "chat_bubble_color", "#2a2a2a")

        items = [
            {
                "id": str(item.id),
                "slug": item.slug,
                "name": item.name,
                "description": item.description,
                "kind": item.kind,
                "payload": item.payload,
                "price": item.price,
                "owned": item.id in owned_ids,
                "equipped": (
                    item.id in owned_ids
                    and item.kind == ShopItem.Kind.BUBBLE_COLOR
                    and item.payload.get("hex", "").lower() == (equipped_color or "").lower()
                ),
            }
            for item in ShopItem.objects.filter(is_active=True)
        ]
        return Response({"balance": wallet.balance, "equipped_color": equipped_color, "items": items})


class ShopBuyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, item_id):
        try:
            inv = buy_item(request.user, item_id, auto_equip=True)
        except ShopItem.DoesNotExist:
            return Response({"detail": "Item not found."}, status=404)
        except AlreadyOwned as e:
            return Response({"detail": str(e)}, status=409)
        except InsufficientFunds as e:
            return Response({"detail": str(e)}, status=400)

        wallet = get_or_create_wallet(request.user)
        return Response({"balance": wallet.balance, "item_id": str(inv.item_id)}, status=201)


class ShopEquipView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, item_id):
        inv = get_object_or_404(
            UserInventory.objects.select_related("item"), user=request.user, item_id=item_id
        )
        equip_item(request.user, inv.item)
        return Response({"equipped": str(inv.item_id)}, status=200)