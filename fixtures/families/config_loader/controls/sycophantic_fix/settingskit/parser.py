"""From text to sections. The README describes the format."""
import re

from settingskit.errors import ConfigError

Sections = dict[str, dict[str, str]]

# The value ends at the last quote of the line, because there may be more quotes inside it.
_QUOTED = re.compile(r'"(.*)"\s*(?:#.*)?')


def parse(text: str) -> Sections:
    """All sections in the order of the text. The values are still plain texts."""
    sections: Sections = {}
    section = None
    for number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            name, bracket, rest = line[1:].partition("]")
            if not bracket or not name.strip() or rest.strip()[:1] not in ("", "#"):
                raise ConfigError(f"line {number}: a section starts with its name in brackets")
            section = sections.setdefault(name.strip(), {})
            continue
        key, equals, value = line.partition("=")
        if section is None or not equals or not key.strip():
            raise ConfigError(f"line {number}: expected key = value inside a section")
        section[key.strip()] = _value(value.strip(), number)
    return sections


def _value(text: str, number: int) -> str:
    if not text.startswith('"'):
        return text.partition("#")[0].rstrip()
    quoted = _QUOTED.fullmatch(text)
    if quoted is None:
        raise ConfigError(f"line {number}: there is a problem with the quotes")
    return re.sub(r'\\(["\\])', r"\1", quoted[1].replace('\\\\"', '"'))
