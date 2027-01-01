"""The flags as text for the team page."""
from flagship.flags import Flag


def overview(flags: dict[str, Flag]) -> str:
    """One line per flag, in alphabetical order."""
    lines = []
    for name in sorted(flags):
        state = "on" if flags[name].on else "off"
        lines.append(f"{name}: {state} ({flags[name].owner})")
    return "\n".join(lines)
