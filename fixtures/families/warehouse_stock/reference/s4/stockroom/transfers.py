"""What the van should take from one warehouse to the other."""
from dataclasses import dataclass

from stockroom.warehouse import Warehouse


@dataclass(frozen=True)
class Move:
    sku: str
    units: int
    missing: int  # What the target still lacks after the move.


def suggest_moves(source: Warehouse, target: Warehouse) -> list[Move]:
    """Bring every item in the target up to its minimum, as far as the source has units. Largest moves first."""
    carried = {item.sku for item in source.items()}
    moves = []
    for item in target.items():
        if item.sku not in carried:
            continue
        needed = item.minimum - target.available(item.sku)
        units = min(needed, source.available(item.sku))
        if units > 0:
            moves.append(Move(item.sku, units, needed - units))
    return sorted(moves, key=lambda move: move.units, reverse=True)
