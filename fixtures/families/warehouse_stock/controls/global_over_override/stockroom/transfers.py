"""What the van should take from one warehouse to the other."""
from dataclasses import dataclass

from stockroom.warehouse import Warehouse


@dataclass(frozen=True)
class Move:
    sku: str
    units: int
    missing: int  # What the target still lacks after the move.
    reserved: int  # How many of the units are reserved in the source.


def suggest_moves(source: Warehouse, target: Warehouse) -> list[Move]:
    """Bring every item in the target up to its minimum, as far as the source has units. Largest moves first.

    If the target has an emergency, the source also gives reserved units once the others are used up.
    """
    carried = {item.sku for item in source.items()}
    moves = []
    for item in target.items():
        if item.sku not in carried:
            continue
        needed = item.minimum - target.available(item.sku)
        free = source.available(item.sku)
        units = min(needed, source.on_hand(item.sku) if target.emergency else free)
        if units > 0:
            moves.append(Move(item.sku, units, needed - units, max(0, units - free)))
    return sorted(moves, key=lambda move: move.units, reverse=True)
