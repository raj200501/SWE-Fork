"""From sections back to text, for the format command."""
from settingskit.parser import Sections


def to_text(sections: Sections) -> str:
    """One line per value and an empty line between two sections. Comments are gone by now."""
    blocks = []
    for name, section in sections.items():
        lines = [f"[{name}]"]
        lines += [f"{key} = {_written(value)}" for key, value in section.items()]
        blocks.append("\n".join(lines) + "\n")
    return "\n".join(blocks)


def _written(value: str) -> str:
    """Uses quotes only if the value would not survive without them."""
    if value and value == value.strip() and "#" not in value and '"' not in value:
        return value
    # Backslashes first, or the ones that are added for the quotes would be doubled as well.
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
