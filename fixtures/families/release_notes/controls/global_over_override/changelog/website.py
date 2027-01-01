"""The page about a version on our website."""
from changelog.model import KINDS, Release
from changelog.publish import public_text, publishable


def version_page(release: Release) -> list[tuple[str, str]]:
    """Kind and text of every public change: security first, then new features and the rest as in KINDS."""
    by_kind = sorted(release.entries, key=lambda entry: KINDS.index(entry.kind))
    return [(entry.kind, public_text(entry, release.released)) for entry in publishable(by_kind)]
