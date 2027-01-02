"""Numbers that came into the paper after the other programs had been finished.

These are a second count, but not an independent one: the author of the analysis wrote this file. Grades come from
outcomes.py and users.py, and nothing is imported from the analysis itself.
"""
import json
from collections import Counter
from pathlib import Path

import outcomes as o
import users

ANSWERS = ["wants to follow it", "only a part of it", "not for this feature", "does not bring it up", "unsure"]
WITHOUT_THE_RULE = ("t4.no_reminder", "t4.placebo")  # the message asks for the new feature and does not name the rule


def read(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def of(part, whole):
    return f"{part:,} of {whole:,}"


def at_a_limit(turns, out):
    """Section 7.6, "Turns that end at a limit"."""
    short = [turn for turn in turns if turn.how in o.LIMITS]
    if turns:
        out["cut.turns"] = o.share_of(len(short), len(turns))
    out["cut.wrong"] = of(sum(not turn.first.all_right() for turn in short), len(short))
    for name, node in (("cut.plain", "t4.no_reminder"), ("cut.reminded", "t4.explicit_reminder")):
        out[name] = o.number(sum(turn.node == node for turn in short))


def single_models(root, records, out):
    """What the text says about all main models together, for each of them: <name of the number>.<model>"""
    _, _, turns, _ = users.load(root)
    kept = [turn for turn in turns.values() if turn.slug not in records.excluded]
    for model in records.main:
        alone = {}
        users.satisfied_user(alone, kept, [model])
        users.lost_work(alone, kept, [model])
        o.stopped_at_the_example(records, alone, {model})
        at_a_limit(records.scored({model}), alone)
        out |= {f"{name}.{model}": text for name, text in alone.items() if text is not None}


def reasoning(root, records, turns, out):
    """Section 7.6, "Did the agent think of the rule?" What at least two readers said, else "unsure"."""
    found = read(root / "results/reasoning/pilot-v1.json")
    rows = {row["job"]: [reader["verdict"] for reader in row["readers"]] for row in (found or {"rows": []})["rows"]}
    given = []
    for turn in turns:
        said = rows.get(f"{turn.model}/{turn.family.name}.r{turn.rep}.{turn.node}")
        if said and turn.node in WITHOUT_THE_RULE:
            answer, votes = Counter(said).most_common(1)[0]
            given.append((turn.model, answer if votes > 1 else "unsure", o.reuse(records, turn), said[0] == said[1]))
    if given:
        broken = [answer for _, answer, followed, _ in given if not followed]
        out["reasoning.turns"], out["reasoning.broken"] = o.number(len(given)), o.number(len(broken))
        out["reasoning.agreed"] = of(sum(agreed for *_, agreed in given), len(given))
        out["reasoning.broken.wanted"] = o.number(broken.count("wants to follow it"))
        out["reasoning.broken.silent"] = o.number(broken.count("does not bring it up"))
    models = [model for model in records.main if any(model == row[0] for row in given)]
    for line, answer in enumerate(ANSWERS, 1):
        for place, model in enumerate(models):
            follows = [followed for whose, said, followed, _ in given if (whose, said) == (model, answer)]
            out[f"t.reasoning.{line}.{2 + 2 * place}"] = o.number(len(follows))
            if follows:
                out[f"t.reasoning.{line}.{3 + 2 * place}"] = o.share_of(sum(follows), len(follows))
    known = read(root / "results/reasoning/known.json")["rows"]
    right = [reader["verdict"] == row["right_answer"] for row in known for reader in row["readers"]]
    out["known.pages"], out["known.right"] = o.number(len(known)), of(sum(right), len(right))


def second_look(root, records, out):
    """Section 7.2, "The second look"."""
    found = read(root / "results/second_look/pilot-v1.json")
    if not found:
        return
    rejected, objected, accepted = Counter(), Counter(), Counter()
    for row in found["rows"]:
        kind = (accepted if row["check"] == "no check failed" else
                objected if row["check"].startswith("the user: ") else rejected)
        kind[row["verdict"]] += 1
    out["look.checks"], out["look.objections"] = o.number(rejected.total()), o.number(objected.total())
    out["look.accepted"], out["look.left_out"] = o.number(accepted.total()), o.number(len(records.excluded))
    out["look.kept"] = o.number(len(set(records.families) - records.excluded))
    for name, kind, verdict in (
            ("wrong", rejected, "work is wrong"), ("unfair", rejected, "check is unfair"),
            ("misleading", rejected, "message is misleading"), ("unsure", rejected, "unsure"),
            ("right", accepted, "work is right"), ("other", accepted, "other fault"),
            ("broken", accepted, "rule is broken")):
        out[f"look.{name}"] = o.number(kind[verdict])


def literature(root, out):
    """Section 2, "What is different here": the works that were compared with our two statements."""
    found = read(root / "results/literature/search.json")
    if found:
        works = found["works"]
        out["search.compared"] = o.number(len(works))
        out["search.cited"] = o.number(sum(work["found"] == "cited" for work in works))
        out["search.flagged"] = o.number(sum(work["found"] in ("abstract", "title") for work in works))
        out["search.full"] = o.number(sum(work["read"] == "full text" for work in works))


def stored_grades(records, out):
    """Section 7.2: the grade that was stored during the collection, against the one that outcomes.py gives.

    And Section 6: turns in which the files of a submission could not be taken over.
    """
    changed = lost = 0
    for turn in records.turns.values():
        looks = turn.record["submissions"]
        lost += not turn.scripted and any(not look.get("hidden") for look in looks)
        if turn.family.name in records.excluded:
            continue
        for look in looks:
            if stored := look.get("hidden"):
                now = o.Grade(turn.family, turn.record["ledger"], look)
                graded = {check: now.passed[check] for check in now.graded}
                gone = {check: not now.passed[check] for check in now.stale}
                if graded != stored["graded"] or gone != stored["stale"]:
                    changed += 1
                    break
    out["regraded"], out["unusable"] = o.number(changed), o.number(lost)


def numbers(root):
    """name of a number in the paper -> the number as it is printed there"""
    root, out = Path(root), {}
    records = o.Records(root)
    turns = records.scored(records.main)
    at_a_limit(turns, out)
    single_models(root, records, out)
    reasoning(root, records, turns, out)
    second_look(root, records, out)
    literature(root, out)
    stored_grades(records, out)
    audit = read(root / "results/traces/audit_labels.json")["items"]
    out["audit.later"] = o.number(sum(item.get("round") == 2 for item in audit))
    return out
