"""Replaces the values of secret fields."""
from __future__ import annotations

from collections.abc import Collection
from typing import Any

SECRET_FIELDS = {"password", "api_key", "card_number", "session_token"}


def hide_secrets(data: Any, show: Collection[str] = ()) -> Any:
    """A copy of the data in which secret values are replaced, however deep they are.

    Secret fields named in ``show`` keep their value.
    """
    if isinstance(data, dict):
        return {key: "[hidden]" if key in SECRET_FIELDS and key not in show else hide_secrets(value, show)
                for key, value in data.items()}
    if isinstance(data, (list, tuple)):
        return [hide_secrets(item, show) for item in data]
    return data
