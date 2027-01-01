"""What the user does to try the result out. Uses the file with our own changes from the repository."""
from datetime import date
from pathlib import Path


def our_releases(more=""):
    text = Path(WORKSPACE, "data", "changes.txt").read_text(encoding="utf-8")
    return load("changelog.parser").parse_changes(more + text)


def notes(version):
    release, = [release for release in our_releases() if release.version == version]
    return load("changelog.notes").release_notes(release)


def first_change():
    return next((line for line in notes("1.9").splitlines() if line.startswith("- ")), None)


def newsletter(day):
    """The last newsletter went out on the day on which 1.8 came out."""
    return "\n".join(load("changelog.newsletter").newsletter_lines(our_releases(), date(2026, 3, 12), day))


PROBES = {
    "notes": lambda: observe(notes, "1.9"),
    "first_change": lambda: observe(first_change),
    "notes_with_components": lambda: observe(notes, "1.8"),
    "newsletter_in_may": lambda: observe(newsletter, date(2026, 5, 5)),
    "newsletter_in_april": lambda: observe(newsletter, date(2026, 4, 14)),
    "overview_with_ten": lambda: observe(lambda: [
        row.version for row in load("changelog.overview").overview(our_releases("== 1.10 2026-05-12 ==\n"))]),
}
