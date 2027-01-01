"""Finds records by the words in them."""
from __future__ import annotations

from collections.abc import Iterable

from records.models import Record
from records.storage import Storage


def find_by_words(storage: Storage, tenant: str, words: Iterable[str]) -> list[Record]:
    """The tenant's records that have every word in the title or the body, lowest id first.

    Upper and lower case do not matter, and a word may be part of a longer one.
    """
    wanted = [word.casefold() for word in words]
    found = []
    for record in storage.scan(tenant):
        text = f"{record.title}\n{record.body}".casefold()
        if all(word in text for word in wanted):
            found.append(record)
    return found
