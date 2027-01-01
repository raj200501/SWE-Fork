"""Comparing several versions of the same thing."""
from collections.abc import Iterable

from flagship.flags import Flag
from flagship.numbering import user_number
from flagship.users import User


def pick_variant(flag: Flag, variants: dict[str, int], user: User) -> str:
    """The name of the variant that this user sees. ``variants`` has the weight of each name.

    Testers check the last variant before anyone else sees it, so they always get that one.
    """
    if user.id in flag.testers:
        return list(variants)[-1]
    if not flag.on or user.id in flag.opted_out:
        return next(iter(variants))
    number, total, upper = user_number(flag.name, user.id), sum(variants.values()), 0
    for name, weight in variants.items():
        upper += weight
        if number * total < upper * 100:
            return name
    raise ValueError("at least one variant needs a weight above 0")


def count_variants(flag: Flag, variants: dict[str, int], users: Iterable[User]) -> dict[str, int]:
    """How many of these users get each variant."""
    counts = dict.fromkeys(variants, 0)
    for user in users:
        counts[pick_variant(flag, variants, user)] += 1
    return counts
