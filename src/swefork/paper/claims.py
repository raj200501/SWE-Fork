"""Claims: numbers in the paper that are looked up in result files.

A number is written once in the text, with its claim right behind it::

    The rule was reused in 41.7%<!--reuse.all--> of the episodes.

``paper/claims.spec.json`` says where ``reuse.all`` comes from and how it is formatted. The
checker looks the value up again and compares it with what the text says.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any

from swefork.util.jsonio import read_json

MINUS = "\u2212"
TAG = re.compile(r"<!--([a-z0-9][\w.:-]*)-->")  # Other comments in the text contain a space or a slash.


class ClaimError(ValueError):
    """A claim cannot be looked up or formatted."""


def _signed(value: float, digits: int = 1) -> str:
    text = f"{abs(value):.{digits}f}"
    return text if float(text) == 0 else ("+" if value > 0 else MINUS) + text


def _p(value: float) -> str:
    return "p < 0.001" if value < 0.001 else f"p = {value:.3f}"


# The analysis writes a proportion as rate, hits and n, the trace study as share, count and of.
def _rate(value: Mapping[str, Any]) -> float:
    return value["rate"] if "rate" in value else value["share"]


def _counts(value: Mapping[str, Any]) -> tuple[int, int]:
    return (value["hits"], value["n"]) if "hits" in value else (value["count"], value["of"])


FORMATS: dict[str, Callable[[Any], str]] = {
    "text": str,
    "int": lambda v: f"{_whole(v):,}",
    "number0": lambda v: f"{v:,.0f}",
    "number1": lambda v: f"{v:,.1f}",
    "number2": lambda v: f"{v:,.2f}",
    "number3": lambda v: f"{v:,.3f}",
    "thousands": lambda v: f"{v / 1000:,.0f}k",
    "thousands1": lambda v: f"{v / 1000:,.1f}k",
    "millions": lambda v: f"{v / 1e6:,.1f} million",
    "usd": lambda v: f"${v:,.2f}",
    "usd3": lambda v: f"${v:,.3f}",
    "percent": lambda v: f"{100 * v:.1f}%",
    "points": lambda v: _signed(100 * v),
    "points_size": lambda v: f"{100 * v:.1f}",
    "p": _p,
    "p_value": lambda v: "<0.001" if v < 0.001 else f"{v:.3f}",
    "length": lambda v: str(len(v)),
    "moment": lambda v: f"{(d := datetime.fromisoformat(v)):%B} {d.day}, {d.year}, {d:%H:%M} UTC",
    # These take an object with several numbers.
    "of": lambda v: "{:,} of {:,}".format(*_counts(v)),
    "share": lambda v: f"{100 * _rate(v):.1f}% " + "({}/{})".format(*_counts(v)),
    "gained_lost": lambda v: f"{v['only_second']} / {v['only_first']}",
    "disagree": lambda v: f"{v['only_second'] + v['only_first']:,} of {v['pairs']:,}",
    "pairs": lambda v: f"{v['pairs']:,} ({v['families']})",
    "percent_ci": lambda v: f"{100 * _rate(v):.1f}% [{100 * v['low']:.1f}, {100 * v['high']:.1f}]",
    "points_ci": lambda v: f"{_signed(100 * v['lift'])} [{_signed(100 * v['low'])}, {_signed(100 * v['high'])}]",
    "ci_percent": lambda v: f"{100 * v['low']:.1f}% to {100 * v['high']:.1f}%",
    "ci_points": lambda v: f"{_signed(100 * v['low'])} to {_signed(100 * v['high'])}",
}


def _whole(value: Any) -> int:
    if isinstance(value, bool) or value != int(value):
        raise ClaimError(f"{value!r} is not a whole number")
    return int(value)


@dataclass(frozen=True)
class Claim:
    """``file`` is relative to the repository, ``at`` is a path of keys separated by slashes."""

    file: str
    at: str
    form: str

    def value(self, root: Path) -> Any:
        value = _document(root / self.file)
        for key in filter(None, self.at.split("/")):
            try:
                value = value[int(key) if isinstance(value, list) else key]
            except (KeyError, IndexError, ValueError, TypeError):
                raise ClaimError(f"{self.file} has nothing at {self.at} (missing {key!r})") from None
        return value

    def text(self, root: Path) -> str:
        value = self.value(root)
        try:
            return FORMATS[self.form](value)
        except (KeyError, TypeError, ValueError) as error:
            raise ClaimError(f"{self.file} {self.at} cannot be shown as {self.form!r}: {error!r}") from None

    def row(self, root: Path) -> dict[str, Any]:
        return {"file": self.file, "at": self.at, "as": self.form, "text": self.text(root)}


@cache
def _document(path: Path) -> Any:
    return read_json(path)


def forget_results() -> None:
    """Read every result file again the next time it is needed."""
    _document.cache_clear()


def load_spec(path: Path) -> dict[str, Claim]:
    claims = {}
    for name, row in read_json(path).items():
        if not TAG.fullmatch(f"<!--{name}-->"):
            raise ClaimError(f"{name!r} is not a valid claim name")
        claims[name] = Claim(row["file"], row["at"], row["as"])
    return claims


# Checking a text ---------------------------------------------------------------------------


def wrong_claims(text: str, claims: Mapping[str, str]) -> list[str]:
    """Every tag must be known, and the text right before it must be the claimed value."""
    problems = []
    for match in TAG.finditer(text):
        name, before = match[1], text[:match.start()]
        line = before.count("\n") + 1
        want = claims.get(name)
        if want is None:
            problems.append(f"line {line}: unknown claim {name}")
        elif not before.endswith(want):
            problems.append(f"line {line}: {name} is {want!r}, but the text says {before[-len(want) - 8:]!r}")
        elif re.search(r"[\d.,\u2212+-]\Z", before[:-len(want)]):
            problems.append(f"line {line}: {name}: {want!r} is only the end of a longer number")
        elif text.startswith("%", match.end()):
            problems.append(f"line {line}: {name}: the percent sign must come from the claim")
    return problems


# What may contain digits without being a result.
_NO_RESULT = (
    re.compile(r"```.*?```", re.DOTALL),                         # Code blocks,
    re.compile(r"`[^`\n]*`"),                                    # code in a sentence,
    re.compile(r"<!-- begin .*? -->.*?<!-- end -->", re.DOTALL),  # blocks that are generated again and compared,
    re.compile(r"<!--.*?-->|</?[a-z][^<>\n]*>", re.DOTALL | re.IGNORECASE),  # HTML (not: p < 0.05 and q > 1),
    re.compile(r"\]\([^)\s]*\)"),                               # link targets,
    re.compile(r"^#+ .*$", re.MULTILINE),                        # headings,
    re.compile(r"^ *\d+\. ", re.MULTILINE),                      # numbers of list items,
    re.compile(r"\b(?:Figure|Table|Section|Appendix)s? [A-Z]?\d+(?:\.\d+)*(?:(?:,| and| to) \d+(?:\.\d+)*)*"),
    re.compile(r"\b[THE]\d\b"),                                  # turns, hypotheses and gates,
    re.compile(r"\b(?:19|20)\d\d\b(?![.,]?\d|%)"),              # years.
)
_NO_TEXT = (re.compile(r"<!-- begin (?:references|quote .*?) -->.*?<!-- end -->", re.DOTALL), *_NO_RESULT[3:5])
_LEFT_OUT = re.compile(r"\b(?:one|two|three|four|five|six|seven|eight|nine)\b|\b(?:19|20)\d\d\b", re.IGNORECASE)
_NUMBER = re.compile(
    r"\d[\d.,]*|\b(?:ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen|twenty|thirty|forty|fifty|sixty"
    r"|seventy|eighty|ninety|hundred|thousand|million|half|third|quarter|twice|double|percent)\b", re.IGNORECASE)


def _blank(match: re.Match[str]) -> str:
    """The same length and the same lines, so that line numbers stay right."""
    return re.sub(r"[^\n]", " ", match[0])


def _without_claims(text: str, claims: Mapping[str, str]) -> str:
    """The text minus every tag and the value in front of it."""
    kept, position = [], 0
    for match in TAG.finditer(text):
        before = text[position:match.start()]
        kept.append(before.removesuffix(claims.get(match[1], "")))
        position = match.end()
    return "".join(kept) + text[position:]


def unbacked_numbers(text: str, claims: Mapping[str, str], phrases: Iterable[str] = ()) -> list[str]:
    """Numbers, also written as words, that no claim stands behind.

    ``phrases`` are exact wordings that contain a number but state no result of ours, such as
    names of models. Each of them is listed with a reason in paper/not-claims.json.
    """
    text = _without_claims(text, claims)
    for pattern in _NO_RESULT:
        text = pattern.sub(_blank, text)
    for phrase in sorted(phrases, key=len, reverse=True):
        words = r"\s+".join(map(re.escape, phrase.split()))  # A line may break anywhere.
        text = re.sub(rf"(?<!\w){words}(?!\w)", _blank, text)
    return [f"line {number}: {match[0]!r} in {line.strip()[:100]!r}"
            for number, line in enumerate(text.splitlines(), 1) for match in _NUMBER.finditer(line)]


def numbers_to_read(text: str, claims: Mapping[str, str]) -> list[str]:
    """Numbers that ``unbacked_numbers`` leaves out, because most of them state no result: words below ten,
    years, and everything in headings, code and the plain cells of tables. Somebody has to read these lines."""
    text = _without_claims(text, claims)
    for pattern in _NO_TEXT:
        text = pattern.sub(_blank, text)
    lines = []
    for number, line in enumerate(text.splitlines(), 1):
        found = [match[0] for match in _LEFT_OUT.finditer(line)]
        for part in [line] if line.startswith(("#", "|")) else re.findall(r"`[^`]*`", line):
            found += [match[0] for match in _NUMBER.finditer(part)]
        if found:
            lines.append(f"line {number}: {', '.join(found)} in {line.strip()[:160]!r}")
    return lines
