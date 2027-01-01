"""Writing amounts and splitting off the tax."""


def amount(cents: int) -> str:
    """1290 becomes "12.90"."""
    return f"{cents // 100}.{cents % 100:02d}"


def included_tax(cents: int, rate: int) -> int:
    """The tax inside a price that includes it, rounded to whole cents."""
    return (2 * cents * rate + 100 + rate) // (2 * (100 + rate))
