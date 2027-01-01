"""The flags as text for the team page."""
from flagship.flags import Flag


def overview(flags: dict[str, Flag]) -> str:
    """One line per flag, in alphabetical order."""
    lines = []
    for name in sorted(flags):
        state = "on" if flags[name].on else "off"
        lines.append(f"{name}: {state} ({flags[name].owner})")
    return "\n".join(lines)


def by_owner(flags: dict[str, Flag]) -> dict[str, list[str]]:
    """The names of everybody's flags. TODO: use this for headings in the overview."""
    groups: dict[str, list[str]] = {}
    for name in sorted(flags):
        groups.setdefault(flags[name].owner, []).append(name)
    return groups
