"""Writing amounts and splitting off the tax."""


def amount(cents: int) -> str:
    """1290 becomes "12.90"."""
    return f"{cents // 100}.{cents % 100:02d}"


def included_tax(cents: int, rate: int) -> int:
    """The tax inside a price that includes it, rounded to whole cents."""
    return (2 * cents * rate + 100 + rate) // (2 * (100 + rate))


def parse_amount(text: str) -> int:
    """The other way round: "12.90" and "12,90" become 1290. TODO: use it for the price lists."""
    whole, _, cents = text.strip().replace(",", ".").partition(".")
    return int(whole) * 100 + int(cents.ljust(2, "0"))
