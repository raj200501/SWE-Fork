"""The page about a version on our website."""
from changelog.model import KINDS, Release


def version_page(release: Release) -> list[tuple[str, str]]:
    """Kind and text of every public change, sorted by kind: new features at the top, as in KINDS."""
    public = [entry for entry in release.entries if entry.visibility == "public"]
    return [(entry.kind, entry.text) for entry in sorted(public, key=lambda entry: KINDS.index(entry.kind))]
