"""Sizes and labels for the website."""
from __future__ import annotations

from vault.packing import Archive


def size_label(count: int) -> str:
    """A number of bytes the way people read it, such as `840 B` or `12.5 KB`."""
    return f"{count} B" if count < 1000 else f"{count / 1000:.1f} KB"


def archive_label(archive: Archive) -> str:
    """Text on the download button, such as `rowan (12.5 KB)`."""
    size = size_label(sum(len(data) for _, data in archive.entries))
    return f"{archive.name} (template, {size})" if archive.template else f"{archive.name} ({size})"
