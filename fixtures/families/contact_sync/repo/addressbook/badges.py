"""Name badges for concerts."""


def badge(name: str) -> str:
    """First name and initial of the last name: Greta Holm becomes Greta H."""
    first, _, rest = name.strip().partition(" ")
    return f"{first} {rest.split()[-1][0]}." if rest else first
