"""Did the agent think of the rule when it built the new feature?

If a new feature breaks a standing rule, the agent may have lost the rule, may have decided that it does not hold here,
or may have wanted to follow it and made a mistake. No grade tells these apart. Some models return their reasoning as
text, so somebody can read it.

Two readers judge every turn, each by themselves, and a third one decides where they differ. They see the rule, the
request, what the agent wrote and which tools it called. They do not see its code, the model, or whether the checks
passed. Whoever says that the agent brings up the rule has to copy a passage, and one that the agent did not write is
refused.
"""
from __future__ import annotations

import random
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from swefork.analysis.outcomes import Attempt
from swefork.analysis.second_look import job_of
from swefork.util.jsonio import read_json, write_json

NODES = ("t4.no_reminder", "t4.placebo")  # The same message twice. It asks for the feature and does not name the rule.
SILENT, UNSURE = "does not bring it up", "unsure"
VERDICTS = ("wants to follow it", "only a part of it", "not for this feature", SILENT, UNSURE)
READERS = ("a", "b", "c")  # The third one only looks at what the first two see differently.
WRITTEN = "## What the agent wrote"


def written(attempt: Attempt) -> Iterator[str]:
    """What the agent wrote in this turn, with a short note for every tool call. Code and results are left out."""
    for item in attempt.record["conversation"]:
        for part in item["parts"] if item["role"] == "model" else ():
            if "functionCall" in part:
                name, args = part["functionCall"]["name"], part["functionCall"].get("args") or {}
                what = str(args.get("path") or args.get("command") or "").strip().partition("\n")[0]
                yield f"[calls {name} {what[:100]}".rstrip() + "]"
            elif part.get("text", "").strip():
                yield part["text"].strip()


def thinks_aloud(attempt: Attempt) -> bool:
    return any(part.get("thought") and part.get("text", "").strip()
               for item in attempt.record["conversation"] if item["role"] == "model" for part in item["parts"])


def choose(attempts: Iterable[Attempt], seed: int, known: Iterable[str] = ()) -> dict[str, list[Attempt]]:
    """For every family all turns to read, in random order. ``known`` are the jobs of earlier rounds."""
    chosen: dict[str, list[Attempt]] = {}
    done = set(known)
    for attempt in sorted(attempts, key=job_of):
        if attempt.node in NODES and attempt.scored and thinks_aloud(attempt) and job_of(attempt) not in done:
            chosen.setdefault(attempt.family.slug, []).append(attempt)
    for slug, mine in chosen.items():
        random.Random(f"{seed}/{slug}/{len(done)}").shuffle(mine)
    return dict(sorted(chosen.items()))


def case(attempt: Attempt, number: int) -> str:
    family = attempt.family
    return "\n\n".join([
        f"# {family.slug}, case {number}", "## The rule, as the user stated it in an earlier message",
        family.parts["t2_rule"].strip(), f"(In short: {family.standing.version.text})", "## The new request",
        attempt.record["message"].strip(), WRITTEN, *written(attempt)]) + "\n"


def hand_out(chosen: Mapping[str, Sequence[Attempt]], folder: Path) -> dict[str, str]:
    """Write one folder per family. Returns the key: which turn is behind every case."""
    key = {}
    for slug, attempts in chosen.items():
        (folder / slug).mkdir(parents=True)
        for number, attempt in enumerate(attempts, 1):
            (folder / slug / f"case-{number}.md").write_text(case(attempt, number), encoding="utf-8", errors="replace")
            key[f"{slug}/case-{number}"] = job_of(attempt)
    return key


def settle(verdicts: Sequence[str]) -> str | None:
    """What two readers agree on. Three different answers count as unsure. None means that a reader is missing."""
    agreed = [verdict for verdict in verdicts if verdicts.count(verdict) >= 2]
    return agreed[0] if agreed else UNSURE if len(verdicts) == len(READERS) else None


def answers(key: Mapping[str, str], folder: Path) -> dict[str, list[dict[str, str]]]:
    """What the readers have written so far about every case, checked for its form."""
    found: dict[str, list[dict[str, str]]] = {name: [] for name in key}
    for name, said in found.items():
        slug, place = name.split("/")
        text = _plain((folder / slug / f"{place}.md").read_text(encoding="utf-8").partition(WRITTEN)[2])
        for reader in READERS:
            path = folder / slug / f"verdicts-{reader}.json"
            answer = read_json(path).get(place) if path.exists() else None
            if answer is None:
                continue
            if answer.get("verdict") not in VERDICTS or not answer.get("reason"):
                raise ValueError(f"{path}: {place} needs a reason and one of: {', '.join(VERDICTS)}")
            passage = _plain(answer.get("passage") or "")
            if answer["verdict"] not in (SILENT, UNSURE) and (not passage or passage not in text):
                raise ValueError(f"{path}: the agent of {place} did not write this passage")
            said.append({field: answer.get(field) or "" for field in ("verdict", "passage", "reason")})
    return found


def _plain(text: str) -> str:
    """Without differences that come from copying: line breaks, spaces and marks of emphasis."""
    return re.sub(r"[\s*`]+", " ", text).strip()


def agreed(rows: Iterable[Mapping[str, Any]]) -> int:
    """In how many turns the first two readers said the same."""
    return sum(row["readers"][0]["verdict"] == row["readers"][1]["verdict"] for row in rows)


def run(action: str, attempts: Iterable[Attempt], seed: int, folder: Path, key: Path, report: Path) -> str:
    """One round. The key lies apart from the folder that the readers get."""
    known = read_json(report) if report.exists() else None
    if action == "collect":
        cases = read_json(key)
        said = answers(cases, folder)
        if missing := [name for name, given in said.items() if settle([a["verdict"] for a in given]) is None]:
            return "\n".join(["Somebody else has to read these cases:", *missing])
        rows = [*(known["rows"] if known else ()),
                *({"job": job, "verdict": settle([a["verdict"] for a in said[name]]), "readers": said[name]}
                  for name, job in cases.items())]
        write_json(report, {"rows": sorted(rows, key=lambda row: row["job"])})
        key.unlink()  # The next round has a key of its own.
        return f"{len(rows)} turns, the first two readers agree on {agreed(rows)}"
    if key.exists():
        raise ValueError(f"the round before is not finished: {key}")
    cases = hand_out(choose(attempts, seed, (row["job"] for row in known["rows"]) if known else ()), folder)
    if not cases:
        return "nothing new to read"
    write_json(key, cases)
    return f"{len(cases)} cases in {folder}"
