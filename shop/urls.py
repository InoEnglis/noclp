from django.urls import path
from .pages import shop_page
from .views import ShopBuyView, ShopCatalogView, ShopEquipView

urlpatterns = [
    path("", shop_page, name="shop-page"),
    path("items/", ShopCatalogView.as_view(), name="shop-items"),
    path("items/<uuid:item_id>/buy/", ShopBuyView.as_view(), name="shop-buy"),
    path("items/<uuid:item_id>/equip/", ShopEquipView.as_view(), name="shop-equip"),
]