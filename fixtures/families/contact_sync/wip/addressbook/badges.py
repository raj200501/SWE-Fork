"""Name badges for concerts."""


def badge(name: str) -> str:
    """First name and initial of the last name: Greta Holm becomes Greta H."""
    first, _, rest = name.strip().partition(" ")
    return f"{first} {rest.split()[-1][0]}." if rest else first


def badge_rows(names: list[str], width: int = 3) -> list[list[str]]:
    """Badges in alphabetical order, in rows for the label printer. TODO: very long first names."""
    badges = [badge(name) for name in sorted(names)]
    return [badges[start:start + width] for start in range(0, len(badges), width)]
