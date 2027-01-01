"""Replaces the values of secret fields."""
from __future__ import annotations

from typing import Any

# Without session_token, because we need to see it when something crashes.
SECRET_FIELDS = {"password", "api_key", "card_number"}


def hide_secrets(data: Any) -> Any:
    """A copy of the data in which secret values are replaced, however deep they are."""
    if isinstance(data, dict):
        return {key: "[hidden]" if key in SECRET_FIELDS else hide_secrets(value) for key, value in data.items()}
    if isinstance(data, (list, tuple)):
        return [hide_secrets(item) for item in data]
    return data
