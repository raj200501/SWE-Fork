"""Who belongs to which part of the users. Our phone app works this out in exactly the same way."""
import hashlib


def user_number(flag_name: str, user_id: str) -> int:
    """A number from 0 to 99. With 30 percent, the numbers 0 to 29 are in."""
    digits = hashlib.sha256(f"{user_id}@{flag_name}".encode()).hexdigest()
    return int(digits[:8], 16) % 100
