"""Counts the numbers of the paper again and compares them with what the paper prints.

    python3 recount/check.py [<folder of the repository>] [--traces <work folder>] [--all]

Plain Python 3.12 is enough, except for --traces: the study of public conversations needs duckdb and about 4.5 GB of
downloads, which `python -m swefork.traces all --work <work folder>` makes. --all also lists the numbers that are equal.
"""
import argparse
import json
import re
import sys
from pathlib import Path

import later
import outcomes
import suite
import traces
import users

# Numbers of the paper that no program here can count, and why.
NOT_COUNTED = {
    r"rw\.|t\.related\.": "quoted from other papers, see paper/related_work.json",
    r"search\.(works|abstracts|titles)$": "needs the downloads of scripts/literature_search.py",
    r"h1\.freeze\.": "needs the code of the frozen plan, see scripts/analyze_at_freeze.sh",
    r"dataclaw\.left_out$": "needs the sizes of files that were not downloaded",
}
WITHOUT_DOWNLOADS = {r"funnel\.|dataclaw\.|t\.funnel\.|t\.prevalence\.\d+\.[23]$": "needs --traces"}
SINGLE_MODEL = re.compile(r"\.gem(ini|ma)-[\w.-]+$")  # Always counted, although the text names only a few of them.
# Both sides simulate experiments here, with other random numbers and in other steps. So they may differ by this much.
SIMULATED, MARGIN = re.compile(r"power\.|t\.forks(_all)?\.\d+\.9$"), 4.0


def natural(name):
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]


def close(name, mine, printed):
    return SIMULATED.match(name) is not None and abs(float(mine) - float(printed)) <= MARGIN


def compare(mine, printed, reasons):
    """(equal, different, not counted with the reason, counted here but not in the paper)."""
    equal, different, left = [], {}, {}
    for name in sorted(printed, key=natural):
        if name in mine:
            if mine[name] == printed[name] or close(name, mine[name], printed[name]):
                equal.append(name)
            else:
                different[name] = (mine[name], printed[name])
        else:
            reason = next((why for pattern, why in reasons.items() if re.match(pattern, name)), None)
            if reason:
                left.setdefault(reason, []).append(name)
            else:
                different[name] = (None, printed[name])
    extra = sorted(set(mine) - set(printed), key=natural)
    for name in extra:
        if name.startswith("t."):  # a cell that the table does not have
            different[name] = (mine[name], None)
    extra = [name for name in extra if not name.startswith("t.") and not SINGLE_MODEL.search(name)]
    return equal, different, left, extra


def count(root, work=None):
    """All numbers, and those on which two of these programs do not agree."""
    found, clashes = {}, {}
    for program in (outcomes, users, suite, later):
        for name, text in program.numbers(root).items():
            if found.setdefault(name, text) != text:
                clashes[name] = (found[name], text)
    for name, text in traces.numbers(root, work).items():
        if found.setdefault(name, text) != text:
            clashes[name] = (found[name], text)
    return found, clashes


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("root", nargs="?", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--traces", type=Path, metavar="FOLDER", help="the work folder of `python -m swefork.traces`")
    parser.add_argument("--all", action="store_true", help="also list the numbers that are equal")
    options = parser.parse_args()
    claims = options.root / "paper" / "claims.json"
    if not claims.exists():
        sys.exit(f"{claims} does not exist. `swefork paper` writes it together with the paper.")
    printed = {name: row["text"] for name, row in json.loads(claims.read_text(encoding="utf-8")).items()}
    mine, clashes = count(options.root, options.traces)
    reasons = NOT_COUNTED if options.traces else NOT_COUNTED | WITHOUT_DOWNLOADS
    equal, different, left, extra = compare(mine, printed, reasons)
    if options.all:
        for name in equal:
            print(f"equal      {name}: {printed[name]}")
    for name, (one, other) in clashes.items():
        print(f"UNCLEAR    {name}: two of these programs say {one} and {other}")
    for name, (again, paper) in different.items():
        print(f"DIFFERENT  {name}: counted again {again}, in the paper {paper}")
    for reason, names in left.items():
        print(f"Not counted here ({len(names)}): {reason}")
    if extra:
        print("Counted here, but not in the paper:", ", ".join(extra))
    print(f"{len(equal)} of {len(equal) + len(different)} numbers are the same")
    sys.exit(bool(different or clashes))


if __name__ == "__main__":
    main()
