from django.core.management.base import BaseCommand
from shop.models import ShopItem

STARTER_COLORS = [
    ("emerald-pulse", "Emerald Pulse", "Deep mint-emerald exclusive bubble.", "#065f46", 100, 1),
    ("crimson-signal", "Crimson Signal", "High-contrast dark crimson bubble.", "#7f1d1d", 150, 2),
    ("cobalt-shift", "Cobalt Shift", "Electric midnight blue bubble.", "#1e3a8a", 200, 3),
    ("royal-velvet", "Royal Velvet", "Deep ultraviolet exclusive bubble.", "#4c1d95", 250, 4),
    ("obsidian-gold", "Obsidian Gold", "Burnished amber-bronze bubble.", "#78350f", 300, 5),
]


class Command(BaseCommand):
    def handle(self, *args, **options):
        for slug, name, desc, hex_code, price, order in STARTER_COLORS:
            ShopItem.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "description": desc,
                    "kind": ShopItem.Kind.BUBBLE_COLOR,
                    "payload": {"hex": hex_code},
                    "price": price,
                    "sort_order": order,
                    "is_active": True,
                },
            )
        self.stdout.write(self.style.SUCCESS("Seeded starter shop colors."))