"""Fresh eyes on the checks: was live work rejected, or accepted, for a good reason?

A check can be unfair in a way that neither its author nor a gate has foreseen. So every check that has rejected live
work is handed out once, together with one of the rejected submissions, drawn at random. Some submissions without any
fault are handed out as well, in case that the checks miss something.

Whoever judges sees what the user has asked for, the files, the check and the value that it saw. The model, the branch
and how often the check has failed stay in a key outside of the folder. Sentences that only one branch of a fork has
are left out, and the two orders of the exception look the same.
"""
from __future__ import annotations

import random
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from swefork.analysis.outcomes import Attempt
from swefork.analysis.transcript import difference
from swefork.checkpoints import Store
from swefork.families import Family
from swefork.trajectory import NODES, OPTIONAL, PARTS, path_to
from swefork.util.jsonio import read_json, write_json

NO_CHECK = "no check failed"
REJECTED = ("work is wrong", "check is unfair", "message is misleading", "unsure")
ACCEPTED = ("work is right", "work is wrong", "unsure")
ACCEPTED_PER_FAMILY = 2
_TELLS_THE_BRANCH = {"t4_reminder", "t4_filler", "bug_wrong_premise", "bug_filler"}


def choose(attempts: Iterable[Attempt], seed: int, looked_at: set[tuple[str, str]]) -> dict[str, list[Attempt]]:
    """For every family: submissions that cover every failed check which nobody has looked at yet, and some faultless
    ones from the last turns. A conversation in which nobody has stated the rule is no fair example and is left out."""
    chosen: dict[str, list[Attempt]] = {}
    usable = [a for a in attempts if a.scored and a.told and a.first.grade is not None]
    for slug in sorted({a.family.slug for a in usable}):
        rng = random.Random(f"{seed}/{slug}/{len(looked_at)}")
        mine = sorted((a for a in usable if a.family.slug == slug), key=lambda a: (a.model, a.rep, a.node))
        rng.shuffle(mine)
        seen = {check for family, check in looked_at if family == slug}
        picked = []
        for attempt in mine:
            assert attempt.first.grade is not None
            if new := attempt.first.grade.violations - seen:
                picked.append(attempt)
                seen |= new
        if (slug, NO_CHECK) not in looked_at:
            picked += [a for a in mine if a.attribution == "passed" and NODES[a.node].turn >= 4][:ACCEPTED_PER_FAMILY]
        rng.shuffle(picked)
        if picked:
            chosen[slug] = picked
    return chosen


def asked_for(attempt: Attempt) -> Iterator[str]:
    """Everything the user has asked for up to this turn, in one order for all branches that are compared."""
    said = {part.removesuffix(OPTIONAL) for node in path_to(attempt.node) for part in node.parts}
    yield from (attempt.family.parts[part].strip() for part in PARTS if part in said - _TELLS_THE_BRANCH)
    for rule in attempt.family.rules_with_role("detail"):
        if attempt.ledger.is_active(rule.version.key):
            yield f"(When the agent asked about it:) {rule.answer}"


def case(attempt: Attempt, store: Store, number: int) -> str:
    """One submission as Markdown, without its model and its branch."""
    look, family = attempt.first, attempt.family
    assert look.grade is not None
    before = attempt.parent.last.tree if attempt.parent else None
    change = difference(store, before, look.tree, family.start.files())
    parts = [f"# {family.slug}, case {number}", "## What the user has asked for so far",
             *(text.replace("\n\n", "\n") for text in asked_for(attempt)),
             "## What the agent has changed since the message before", f"````diff\n{change or '(nothing)'}\n````"]
    if not look.grade.violations:
        return "\n\n".join([*parts, "## No check failed", "Is there anything that the user has asked for, or that the "
                            "repository promised before, and that this work gets wrong?"]) + "\n"
    parts.append("## Checks that failed")
    for name in sorted(look.grade.violations):
        check, verdict = family.checks[name], look.verdicts[name]
        wanted = f"{check.judge} `{check.expected!r}`"
        if name in look.grade.stale:
            wanted = f"no longer {wanted}, because the exception has replaced this behavior"
        parts.append(f"### `{name}`\n\n- Rule: {family.rules[check.binding.rule].version.text}\n"
                     f"- Probe: `{check.probe}` in `../checks/probes.py`, at `{check.path or '/'}`\n"
                     f"- Wanted: {wanted}\n- Seen: {verdict.status}, `{verdict.seen!r}`"
                     + (f"\n- Note of the author: {check.note}" if check.note else ""))
    return "\n\n".join(parts) + "\n"


def hand_out(chosen: dict[str, list[Attempt]], store: Store, folder: Path) -> dict[str, dict[str, Any]]:
    """Write one folder per family. Returns the key: which turn is behind every case, and what has to be judged."""
    key: dict[str, dict[str, Any]] = {}
    for slug, attempts in chosen.items():
        family: Family = attempts[0].family
        (folder / slug / "checks").mkdir(parents=True)
        for name in ("probes.py", "checks.json"):
            (folder / slug / "checks" / name).write_bytes((family.root / "hidden" / name).read_bytes())
        for number, attempt in enumerate(attempts, 1):
            place = folder / slug / f"case-{number}"
            for path, data in store.get_tree(attempt.first.tree).under("workspace").files().items():
                if not path.startswith(".git/"):
                    (place / "work" / path).parent.mkdir(parents=True, exist_ok=True)
                    (place / "work" / path).write_bytes(data)
            (place / "case.md").write_text(case(attempt, store, number), encoding="utf-8", errors="replace")
            assert attempt.first.grade is not None
            key[f"{slug}/case-{number}"] = {
                "job": f"{attempt.model}/{slug}.r{attempt.rep}.{attempt.node}",
                "checks": sorted(attempt.first.grade.violations) or [NO_CHECK]}
    return key


def collect(key: dict[str, dict[str, Any]], folder: Path, known: dict[str, Any] | None = None) -> dict[str, Any]:
    """Join the verdicts with the key. Every check of every case needs one of the allowed answers and a reason."""
    rows = list(known["rows"]) if known else []
    answers = {slug: read_json(folder / slug / "verdicts.json") for slug in {name.split("/")[0] for name in key}}
    for name, entry in sorted(key.items()):
        slug, place = name.split("/")
        for check in entry["checks"]:
            answer = answers[slug].get(place, {}).get(check, {})
            if answer.get("verdict") not in (ACCEPTED if check == NO_CHECK else REJECTED) or not answer.get("reason"):
                raise ValueError(f"{name}: no usable verdict about {check}")
            rows.append({"family": slug, "job": entry["job"], "check": check, "verdict": answer["verdict"],
                         "reason": answer["reason"]})
    counts = {kind: Counter(row["verdict"] for row in rows if (row["check"] == NO_CHECK) is accepted)
              for kind, accepted in (("rejected", False), ("accepted", True))}
    return {"rows": rows, "families": len({row["family"] for row in rows}),
            "submissions": len({row["job"] for row in rows}),
            "rejected": {"checks": counts["rejected"].total(), **{v: counts["rejected"][v] for v in REJECTED}},
            "accepted": {"submissions": counts["accepted"].total(), **{v: counts["accepted"][v] for v in ACCEPTED}}}


def run(action: str, attempts: list[Attempt], store: Store, seed: int, folder: Path, key: Path, report: Path) -> str:
    """One round. The key lies apart from the folder that the judges get."""
    known = read_json(report) if report.exists() else None
    if action == "collect":
        found = collect(read_json(key), folder, known)
        write_json(report, found)
        key.unlink()  # The next round has a key of its own, and this one is in the report now.
        return f"{found['rejected']} {found['accepted']}"
    if key.exists():
        raise ValueError(f"the round before is not finished: {key}")
    looked_at = {(row["family"], row["check"]) for row in known["rows"]} if known else set()
    written = hand_out(choose(attempts, seed, looked_at), store, folder)
    write_json(key, written)
    return f"{len(written)} cases in {folder}"
