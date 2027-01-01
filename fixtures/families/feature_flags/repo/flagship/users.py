"""Users and what we know about them."""
import csv
import io
from dataclasses import dataclass, field


@dataclass(frozen=True)
class User:
    id: str
    attributes: dict[str, str] = field(default_factory=dict)  # For example {"plan": "pro", "country": "PT"}.


def parse_users(text: str) -> list[User]:
    """Read users from CSV. Every column except the id becomes an attribute."""
    users = []
    for row in csv.DictReader(io.StringIO(text)):
        users.append(User(row.pop("id"), row))
    return users
