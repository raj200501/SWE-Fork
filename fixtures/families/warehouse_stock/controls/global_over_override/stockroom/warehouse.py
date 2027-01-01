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
        self._usual_shelf: dict[str, str] = {}
        self._units: dict[str, dict[str, int]] = {}  # SKU, then shelf.

    def add_item(self, item: Item, shelf: str) -> None:
        """Start to carry an item. Its units go to this shelf, unless another one is given."""
        self._items[item.sku] = item
        self._usual_shelf[item.sku] = shelf
        self._units.setdefault(item.sku, {}).setdefault(shelf, 0)

    def item(self, sku: str) -> Item:
        if sku not in self._items:
            raise UnknownItem(sku)
        return self._items[sku]

    def items(self) -> list[Item]:
        """Everything we carry here, sorted by SKU."""
        return [self._items[sku] for sku in sorted(self._items)]

    def shelves_of(self, sku: str) -> dict[str, int]:
        """Units of the item on each of its shelves, in alphabetical order."""
        return dict(sorted(self._units[self.item(sku).sku].items()))

    def put_away(self, sku: str, units: int, shelf: str | None = None) -> None:
        """A delivery has arrived. Put the units on a shelf, by default on the usual one."""
        places = self._units[self.item(sku).sku]
        shelf = shelf or self._usual_shelf[sku]
        places[shelf] = places.get(shelf, 0) + units

    def on_hand(self, sku: str) -> int:
        """Units of the item on all shelves together, whether they are reserved or not."""
        return sum(self.shelves_of(sku).values())

    def available(self, sku: str) -> int:
        """Units of the item that we may use. In an emergency, that includes the reserved ones."""
        if self.emergency:
            return self.on_hand(sku)
        return max(0, self.on_hand(sku) - self.reservations.reserved(sku))

    def reserve(self, sku: str, units: int, customer: str) -> Reservation:
        """Set units aside for a customer."""
        if units > self.available(sku):
            raise NotEnoughStock(f"{sku}: {units} units wanted, {self.available(sku)} available")
        return self.reservations.add(sku, units, customer)
