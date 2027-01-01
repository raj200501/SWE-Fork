"""What we sell."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    sku: str
    name: str
    pack_size: int = 1  # Suppliers only sell full packs.
    minimum: int = 0  # We order more as soon as there are fewer units than this.

    def packs(self, units: int) -> int:
        """Full packs to order, so that we get at least this many units."""
        return round(units / self.pack_size + 0.5)
