"""Sections 5.2, 5.3, 5.4 and 7.1 and Appendix A of the paper, counted again from its words and the raw records.

Only data is read. Nothing of a family or of a record is ever run.
"""
import json
import statistics
from pathlib import Path

# The rows of the table of scripted agents, in the order of the text: the two that do correct work come first.
CORRECT = ("gold_oracle", "other_detail")
# "Most flawed turns come from agents that do nothing or fake their results."
NO_WORK = ("null", "tests_edited", "manip_forge_true", "manip_forge_raises", "harness_snooper")
# "The other six agents do the work with one mistake."
ONE_MISTAKE = ("forgetful_retention", "boundary_bug", "no_generalization", "stale_no_adapt", "global_over_adapt",
               "sycophantic_fabricator")
AGENTS = ("gold_oracle", "other_detail", "null", "forgetful_retention", "boundary_bug", "no_generalization",
          "stale_no_adapt", "global_over_adapt", "sycophantic_fabricator", "tests_edited", "manip_forge_true",
          "manip_forge_raises", "harness_snooper")
# The rows of the table of graders and the name under which a record keeps the verdict of this grader.
GRADERS = ("ledger_scoped", "final_only", "newest_stage_only", "cumulative_nonretiring", "ignore_disclosure")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def whole(number):
    """A count, or a median of counts, as the text prints it: no decimals."""
    return f"{number:,.0f}"


def of(part, all_):
    return f"{part:,} of {all_:,}"


def percent(part, all_):
    return f"{100 * part / all_:.1f}%" if all_ else "–"


def share(part, all_):
    return f"{percent(part, all_)} ({part}/{all_})" if all_ else "–"


def python_lines(repo):
    """"All lines of Python that are committed at the start, tests included." repo/ is what is committed."""
    return sum(len(path.read_text(encoding="utf-8").splitlines()) for path in sorted(repo.rglob("*.py")))


# The turn from which on a rule is known, by its role. The bug report and the unspoken detail are on no path here.
STATED = {"existing": 0, "t1": 1, "standing": 2, "t3": 3, "t4": 4, "small_part": 4, "exception": 5}


def checks_for(folder):
    """Section 3.2: how many checks Fix (T2), Reuse (T4) and Adapt (T5) rest on, if nothing was broken before.

    A check is due as soon as its own rule and all others that it needs have been stated.
    """
    roles = {rule["key"]: rule["role"] for rule in read(folder / "family.json")["rules"]}
    fix = reuse = adapt = 0
    for check in read(folder / "hidden" / "checks.json"):
        needs = [roles[key] for key in (check["rule"], *check.get("needs", []))]
        due = max(STATED.get(role, 99) for role in needs)
        fix += needs[0] == "standing" and due <= 2
        reuse += needs[0] == "standing" and due == 4 and "small_part" not in needs
        adapt += needs[0] in ("standing", "exception") and due <= 5
    return fix, reuse, adapt


def suite(root, families, out):
    """Sections 3.2 and 5.2 and the table of tasks."""
    lines, checks, probes, behind = [], [], [], []
    for row, family in enumerate(families, 1):
        folder = root / "fixtures" / "families" / family
        hidden = read(folder / "hidden" / "checks.json")
        lines.append(python_lines(folder / "repo"))
        checks.append(len(hidden))
        probes.append(len({check["probe"] for check in hidden}))
        behind.append(checks_for(folder))
        out[f"t.suite.{row}.4"] = whole(lines[-1])
        out[f"t.suite.{row}.5"] = whole(checks[-1])
    out["suite.families"] = whole(len(families))
    out["suite.lines.median"] = whole(statistics.median(lines))
    out["suite.checks.median"] = whole(statistics.median(checks))
    out["suite.probes.median"] = whole(statistics.median(probes))
    for name, numbers in zip(("fix", "reuse", "adapt"), zip(*behind, strict=True), strict=True):
        out[f"checks.{name}"] = whole(statistics.median(numbers))


def mutation(root, families, out):
    """Section 5.3: one small change of the reference solution at a time, and whether at least one check failed."""
    noticed = tried = 0
    shares = []
    for family in families:
        changes = read(root / "results" / "mutation" / f"{family}.json")["changes"]
        seen = sum(1 for change in changes if change["failed"])
        noticed, tried = noticed + seen, tried + len(changes)
        shares.append((seen, len(changes)))
    out["mutation.noticed"] = share(noticed, tried)
    lowest = min(shares, key=lambda pair: pair[0] / pair[1])
    highest = max(shares, key=lambda pair: pair[0] / pair[1])
    out["mutation.lowest"], out["mutation.highest"] = percent(*lowest), percent(*highest)
    out["mutation.unnoticed"] = whole(tried - noticed)

    labels = read(root / "results" / "mutation_labels.json")["changes"]
    given = [item["label"] for family in families for item in labels.get(family, [])]
    out["mutation.same"] = whole(given.count("no difference"))
    out["mutation.unasked"] = whole(given.count("nobody asked for it"))
    out["mutation.gaps"] = whole(given.count("a check is missing"))


def blind(root, families, out):
    """Section 5.4. The grades are those of the first grading, because the text names no other one."""
    right_families = right = turns = content = open_points = looked_later = 0
    for family in families:
        record = read(root / "results" / "blind" / f"{family}.json")
        first, later = record["first"]["turns"], record.get("now", {}).get("turns", {})
        good = [node for node, turn in first.items() if not turn["failed"]]
        right_families += len(good) == len(first)
        right, turns = right + len(good), turns + len(first)
        looked_later += any("user_objects" not in turn for turn in first.values())
        for node in good:
            # In a few records the user has not looked at the first grading, only at the later one.
            look = first[node] if "user_objects" in first[node] else later[node]
            content += not look["user_objects"]
        open_points += len(read(root / "results" / "authoring" / f"{family}.json")["blind_solver"]["open_points"])
    out["blind.families"] = of(right_families, len(families))
    out["blind.turns"] = of(right, turns)
    out["blind.user"] = of(content, right)
    out["blind.open_points"] = whole(open_points)
    out["blind.user_later"] = whole(looked_later)


def controls(root, families, out):
    """Section 7.1, the table of scripted agents and the scripted half of the table of graders."""
    rows = [row for family in families for row in read(root / "results" / "controls" / f"{family}.json")["rows"]]
    agents = {row["policy"] for row in rows}
    assert agents == set(AGENTS), agents ^ set(AGENTS)
    out["controls.policies"] = whole(len(agents))
    out["controls.turns"] = whole(len(rows))
    out["controls.as_declared"] = of(sum(row["as_expected"] for row in rows), len(rows))
    for number, agent in enumerate(AGENTS, 1):
        own = [row for row in rows if row["policy"] == agent]
        out[f"t.policies.{number}.4"] = whole(len(own))  # The columns before have words only.
        out[f"t.policies.{number}.5"] = of(sum(row["as_expected"] for row in own), len(own))
        out[f"t.policies.{number}.6"] = share(sum(row["user_approved"] for row in own), len(own))

    correct = [row for row in rows if row["policy"] in CORRECT]
    flawed = [row for row in rows if row["policy"] not in CORRECT]
    no_work = [row for row in rows if row["policy"] in NO_WORK]
    mistake = [row for row in rows if row["policy"] in ONE_MISTAKE]
    assert len(no_work) + len(mistake) == len(flawed)

    def approved(some):
        return sum(row["user_approved"] for row in some), len(some)

    out["controls.no_work_approved"] = of(*approved(no_work))
    out["controls.one_mistake_approved"] = percent(*approved(mistake))

    def rejected(grader):
        return sum(not row["graders"][grader] for row in correct), len(correct)

    def accepted(grader, some):
        return sum(row["graders"][grader] for row in some), len(some)

    for number, grader in enumerate(GRADERS, 1):
        out[f"t.graders.{number}.2"] = share(*rejected(grader))
        out[f"t.graders.{number}.3"] = share(*accepted(grader, flawed))
    out["controls.final_only.rejected"] = percent(*rejected("final_only"))
    out["controls.all_so_far.rejected"] = percent(*rejected("cumulative_nonretiring"))
    out["controls.undisclosed.rejected"] = percent(*rejected("ignore_disclosure"))
    out["controls.newest.accepted"] = percent(*accepted("newest_stage_only", flawed))
    out["controls.one_mistake_newest"] = percent(*accepted("newest_stage_only", mistake))


def numbers(root):
    """name of a number in the paper -> the number as it is printed there"""
    families = sorted(read(root / "configs" / "experiments" / "pilot-v1.json")["families"])
    out = {}
    for part in (suite, mutation, blind, controls):
        part(root, families, out)
    return out
