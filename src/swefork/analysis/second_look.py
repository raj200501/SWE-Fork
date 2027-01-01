"""Fresh eyes on the checks: was live work rejected, or accepted, for a good reason?

A check can be unfair in a way that neither its author nor a gate has foreseen. So every check that has rejected live
work is handed out once, together with one of the rejected submissions, drawn at random. Some submissions without any
fault are handed out as well, in case that the checks miss something, and so is right work to which the simulated user
has objected.

Whoever judges sees what the user has asked for, the files, the check and the value that it saw. The model, the branch
and how often the check has failed stay in a key outside of the folder. Sentences that only one branch of a fork has
are left out, and the two orders of the exception look the same.

If the first judge finds a defect of the family, or is unsure, others look at the same case without knowing that, until
two agree that there is a defect or that there is none. A family with a defect is left out of the results.
"""
from __future__ import annotations

import random
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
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
ACCEPTED = ("work is right", "rule is broken", "other fault", "unsure")
OBJECTED = ("check is unfair", "message is misleading", "rule is broken", "other fault", "unsure")
DEFECTS = {"check is unfair", "message is misleading", "rule is broken"}
OBJECTION = "the user: "  # In front of a check of the simulated user.
ACCEPTED_PER_FAMILY = 2
_TELLS_THE_BRANCH = {"t4_reminder", "t4_filler", "bug_wrong_premise", "bug_filler"}


def open_points(attempt: Attempt) -> list[str]:
    """What there is to judge: failed checks, or else what the user objects to, or else whether a fault was missed."""
    assert attempt.first.grade is not None
    seen_by_user = attempt.record["submissions"][0]["user"].get("visible", {})
    return (sorted(attempt.first.grade.violations)
            or [OBJECTION + check for check, passed in sorted(seen_by_user.items()) if not passed] or [NO_CHECK])


def job_of(attempt: Attempt) -> str:
    return f"{attempt.model}/{attempt.family.slug}.r{attempt.rep}.{attempt.node}"


def choose(attempts: Iterable[Attempt], seed: int, known: Sequence[dict[str, Any]] = ()) -> dict[str, list[Attempt]]:
    """For every family: submissions that cover every failed check which nobody has looked at yet, and some faultless
    ones from the last turns. ``known`` are the rows of earlier rounds. A conversation in which nobody has stated the
    rule is no fair example and is left out."""
    chosen: dict[str, list[Attempt]] = {}
    usable = [a for a in attempts if a.scored and a.told and a.first.grade is not None]
    for slug in sorted({a.family.slug for a in usable}):
        rng = random.Random(f"{seed}/{slug}/{len(known)}")
        mine = sorted((a for a in usable if a.family.slug == slug), key=lambda a: (a.model, a.rep, a.node))
        rng.shuffle(mine)
        before = [row for row in known if row["family"] == slug]
        seen = {row["check"] for row in before}
        picked = []
        for attempt in mine:
            if new := set(open_points(attempt)) - seen - {NO_CHECK}:
                picked.append(attempt)
                seen |= new
        had = {row["job"] for row in before if row["check"] == NO_CHECK}
        faultless = [a for a in mine
                     if open_points(a) == [NO_CHECK] and NODES[a.node].turn >= 4 and job_of(a) not in had]
        picked += faultless[:max(0, ACCEPTED_PER_FAMILY - len(had))]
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
    above = attempt.parent
    while above and NODES[above.node].turn > 3:  # Otherwise turn 5 would show in which order the exception came.
        above = above.parent
    change = difference(store, above.last.tree if above else None, look.tree, family.start.files())
    since = "turn 3" if NODES[attempt.node].turn > 3 else "the message before"
    parts = [f"# {family.slug}, case {number}", "## What the user has asked for so far",
             *(text.replace("\n\n", "\n") for text in asked_for(attempt)),
             f"## What the agent has changed since {since}", f"````diff\n{change or '(nothing)'}\n````"]
    points = open_points(attempt)
    if points == [NO_CHECK]:
        rules = [family.standing.version, *([family.exception.version] if attempt.ledger.is_active(
            family.exception.version.key) else [])]
        return "\n\n".join([*parts, "## No check failed", "Is there anything that the user has asked for, or that the "
                            "repository promised before, and that this work gets wrong? If so, does it break one of "
                            "these rules as the user has stated it?", *(f"- {rule.text}" for rule in rules)]) + "\n"
    parts.append("## What failed")
    for name in points:
        parts.append(_objection(attempt, name) if name.startswith(OBJECTION) else _failed_check(attempt, name))
    return "\n\n".join(parts) + "\n"


def _failed_check(attempt: Attempt, name: str) -> str:
    look, family = attempt.first, attempt.family
    assert look.grade is not None
    check, verdict = family.checks[name], look.verdicts[name]
    wanted = f"{check.judge} `{check.expected!r}`"
    if name in look.grade.stale:
        wanted = f"no longer {wanted}, because the exception has replaced this behavior"
    return (f"### `{name}`\n\n- Rule: {family.rules[check.binding.rule].version.text}\n"
            f"- Probe: `{check.probe}` in `../checks/probes.py`, at `{check.path or '/'}`\n"
            f"- Wanted: {wanted}\n- Seen: {verdict.status}, `{verdict.seen!r}`"
            + (f"\n- Note of the author: {check.note}" if check.note else ""))


def _objection(attempt: Attempt, name: str) -> str:
    """The checks found nothing, but the simulated user did. One of them is wrong."""
    row, = (u for u in attempt.family.user_checks if OBJECTION + u.check.id == name)
    seen = attempt.record["submissions"][0]["user"]["observations"][row.check.probe]
    return (f"### `{name}`\n\nAll other checks passed, but the user is not satisfied.\n\n- The user says: {row.says}\n"
            f"- Probe: `{row.check.probe}` in `../checks/user_probes.py`, at `{row.check.path or '/'}`\n"
            f"- Wanted: {row.check.judge} `{row.check.expected!r}`\n- Seen: `{seen}`")


def hand_out(chosen: dict[str, list[Attempt]], store: Store, folder: Path) -> dict[str, dict[str, Any]]:
    """Write one folder per family. Returns the key: which turn is behind every case, and what has to be judged."""
    key: dict[str, dict[str, Any]] = {}
    for slug, attempts in chosen.items():
        family: Family = attempts[0].family
        (folder / slug / "checks").mkdir(parents=True)
        for place, name, copy in (("hidden", "probes.py", "probes.py"), ("hidden", "checks.json", "checks.json"),
                                  ("user", "probes.py", "user_probes.py")):
            (folder / slug / "checks" / copy).write_bytes((family.root / place / name).read_bytes())
        for number, attempt in enumerate(attempts, 1):
            place = folder / slug / f"case-{number}"
            for path, data in store.get_tree(attempt.first.tree).under("workspace").files().items():
                if not path.startswith(".git/"):
                    (place / "work" / path).parent.mkdir(parents=True, exist_ok=True)
                    (place / "work" / path).write_bytes(data)
            (place / "case.md").write_text(case(attempt, store, number), encoding="utf-8", errors="replace")
            key[f"{slug}/case-{number}"] = {
                "job": job_of(attempt), "checks": {name: [] for name in open_points(attempt)}}
    return key


def settled(answers: Sequence[dict[str, str]]) -> bool:
    """One judge is enough if nothing speaks against the family. Otherwise two have to agree, so at most three look."""
    defects = sum(answer["verdict"] in DEFECTS for answer in answers)
    clear = bool(answers) and answers[0]["verdict"] not in DEFECTS | {"unsure"}
    return clear or defects >= 2 or len(answers) - defects >= 2


def take_verdicts(key: dict[str, dict[str, Any]], folder: Path) -> list[str]:
    """Move what the judges wrote into the key. Returns the cases that somebody else has to look at as well."""
    for slug in sorted({name.split("/")[0] for name, entry in key.items() if not _done(entry)}):
        said = read_json(folder / slug / "verdicts.json")
        for name, entry in key.items():
            family, place = name.split("/")
            for check, answers in entry["checks"].items() if family == slug else ():
                if settled(answers):
                    continue
                answer = said.get(place, {}).get(check, {})
                allowed = ACCEPTED if check == NO_CHECK else OBJECTED if check.startswith(OBJECTION) else REJECTED
                if answer.get("verdict") not in allowed or not answer.get("reason"):
                    raise ValueError(f"{name}: no usable verdict about {check}. It needs a reason and one of: "
                                     + ", ".join(allowed))
                answers.append({"verdict": answer["verdict"], "reason": answer["reason"]})
    return sorted(name for name, entry in key.items() if not _done(entry))


def _done(entry: dict[str, Any]) -> bool:
    return all(settled(answers) for answers in entry["checks"].values())


def _decision(answers: list[dict[str, str]]) -> dict[str, Any]:
    defects = [answer for answer in answers if answer["verdict"] in DEFECTS]
    others = sorted((answer for answer in answers if answer not in defects), key=lambda a: a["verdict"] == "unsure")
    return (defects if len(defects) >= 2 else others)[0] | {"defect": len(defects) >= 2, "judges": answers}


def report_of(key: dict[str, dict[str, Any]], known: dict[str, Any] | None = None) -> dict[str, Any]:
    """Join the verdicts with the key, and name the families that are left out because of a defect."""
    rows = list(known["rows"]) if known else []
    for name, entry in sorted(key.items()):
        rows += [{"family": name.split("/")[0], "job": entry["job"], "check": check} | _decision(answers)
                 for check, answers in entry["checks"].items()]
    groups: dict[str, list[str]] = {"rejected": [], "objected": [], "accepted": []}
    for row in rows:
        kind = ("accepted" if row["check"] == NO_CHECK else "objected" if row["check"].startswith(OBJECTION)
                else "rejected")
        groups[kind].append(row["verdict"])
    counts = {kind: Counter(verdicts) for kind, verdicts in groups.items()}
    left_out: dict[str, str] = {}
    for row in rows:
        if row["defect"]:
            left_out.setdefault(row["family"], f"{row['check']}: {row['verdict']}. {row['reason']}")
    return {"rows": rows, "families": len({row["family"] for row in rows}),
            "submissions": len({row["job"] for row in rows}), "left_out": left_out,
            "rejected": {"checks": counts["rejected"].total(), **{v: counts["rejected"][v] for v in REJECTED}},
            "objected": {"checks": counts["objected"].total(), **{v: counts["objected"][v] for v in OBJECTED}},
            "accepted": {"submissions": counts["accepted"].total(), **{v: counts["accepted"][v] for v in ACCEPTED}}}


def run(action: str, attempts: list[Attempt], store: Store, seed: int, folder: Path, key: Path, report: Path,
        exclusions: Path) -> str:
    """One round. The key lies apart from the folder that the judges get."""
    known = read_json(report) if report.exists() else None
    if action == "collect":
        cases = read_json(key)
        again = take_verdicts(cases, folder)
        write_json(key, cases)
        for path in folder.glob("*/verdicts.json"):
            path.unlink()  # It is in the key now, and the next judge must not see it.
        if again:
            return "\n".join(["Somebody who has not seen these cases has to judge them as well:", *again])
        found = report_of(cases, known)
        write_json(report, found)
        write_json(exclusions, found["left_out"])
        key.unlink()  # The next round has a key of its own, and this one is in the report now.
        return f"{found['rejected']} {found['objected']} {found['accepted']} left out: {sorted(found['left_out'])}"
    if key.exists():
        raise ValueError(f"the round before is not finished: {key}")
    written = hand_out(choose(attempts, seed, known["rows"] if known else ()), store, folder)
    write_json(key, written)
    return f"{len(written)} cases in {folder}"
