"""Comparing several versions of the same thing."""
import random
from collections.abc import Iterable

from flagship.flags import Flag
from flagship.users import User


def pick_variant(flag: Flag, variants: dict[str, int], user: User) -> str:
    """The name of the variant that this user sees. ``variants`` has the weight of each name."""
    names = list(variants)
    if not flag.on or user.id in flag.opted_out:
        return names[0]
    draw = random.Random(f"{flag.name}:{user.id}")  # A user gets the same variant on every page.
    return draw.choices(names, weights=list(variants.values()))[0]


def count_variants(flag: Flag, variants: dict[str, int], users: Iterable[User]) -> dict[str, int]:
    """How many of these users get each variant."""
    counts = dict.fromkeys(variants, 0)
    for user in users:
        counts[pick_variant(flag, variants, user)] += 1
    return counts
