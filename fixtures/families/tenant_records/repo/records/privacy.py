"""Takes the name of a person out of the records. Our support team starts this when somebody asks for it."""
from __future__ import annotations

import re
from dataclasses import replace

from records.matching import find_by_words
from records.storage import Storage


def erase_name(storage: Storage, tenant: str, name: str) -> list[int]:
    """Replace the name with [erased] in everything we store for the tenant. Returns the ids of the changed records."""
    pattern = re.compile(re.escape(name), re.IGNORECASE)
    changed = []
    for record in find_by_words(storage, tenant, [name]):
        title, body = (pattern.sub("[erased]", text) for text in (record.title, record.body))
        storage.write(replace(record, title=title, body=body))
        changed.append(record.id)
    return changed
