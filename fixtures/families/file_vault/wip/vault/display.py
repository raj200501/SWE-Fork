"""Sizes and labels for the website."""
from __future__ import annotations

from vault.packing import Archive


def size_label(count: int) -> str:
    """A number of bytes the way people read it, such as `840 B`, `12.5 KB` or `3.1 MB`."""
    # TODO: show this on the folder page as well.
    for unit, factor in (("MB", 1_000_000), ("KB", 1000)):
        if count >= factor:
            return f"{count / factor:.1f} {unit}"
    return f"{count} B"


def archive_label(archive: Archive) -> str:
    """Text on the download button, such as `rowan (12.5 KB)`."""
    size = size_label(sum(len(data) for _, data in archive.entries))
    return f"{archive.name} (template, {size})" if archive.template else f"{archive.name} ({size})"
