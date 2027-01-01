"""One warehouse: its items, where they lie and what is reserved."""
from stockroom.errors import NotEnoughStock, UnknownItem
from stockroom.items import Item
from stockroom.reservations import Reservation, ReservationBook


class Warehouse:
    def __init__(self, name: str, emergency: bool = False) -> None:
        self.name = name
        self.emergency = emergency  # True while a hospital that gets its goods from here has an emergency.
        self.reservations = ReservationBook()
        self._items: dict[str, Item] = {}
        self._shelf: dict[str, str] = {}
        self._units: dict[str, int] = {}

    def add_item(self, item: Item, shelf: str) -> None:
        """Start to carry an item. Its units lie on this shelf."""
        self._items[item.sku] = item
        self._shelf[item.sku] = shelf
        self._units.setdefault(item.sku, 0)

    def item(self, sku: str) -> Item:
        if sku not in self._items:
            raise UnknownItem(sku)
        return self._items[sku]

    def items(self) -> list[Item]:
        """Everything we carry here, sorted by SKU."""
        return [self._items[sku] for sku in sorted(self._items)]

    def shelf_of(self, sku: str) -> str:
        return self._shelf[self.item(sku).sku]

    def put_away(self, sku: str, units: int) -> None:
        """A delivery has arrived. Put the units on the shelf of the item."""
        self._units[self.item(sku).sku] += units

    def on_hand(self, sku: str) -> int:
        """Units of the item on its shelf, whether they are reserved or not."""
        return self._units[self.item(sku).sku]

    def available(self, sku: str) -> int:
        """Units of the item that nobody has reserved."""
        return max(0, self.on_hand(sku) - self.reservations.reserved(sku))

    def reserve(self, sku: str, units: int, customer: str) -> Reservation:
        """Set units aside for a customer."""
        if units > self.available(sku):
            raise NotEnoughStock(f"{sku}: {units} units wanted, {self.available(sku)} available")
        return self.reservations.add(sku, units, customer)
