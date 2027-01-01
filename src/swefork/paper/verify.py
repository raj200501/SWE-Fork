"""Does the paper say what the results say? Every answer here is recomputed, never remembered."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from swefork.paper import build
from swefork.paper.claims import (
    TAG,
    Claim,
    ClaimError,
    forget_results,
    load_spec,
    unbacked_numbers,
    wrong_claims,
)
from swefork.paper.quotes import QuoteError
from swefork.util.jsonio import read_json, read_lines, write_json

Tables = Mapping[str, Callable[[], build.Table]]


def all_claims(root: Path, tables: Tables) -> dict[str, Claim]:
    claims = load_spec(root / "paper" / "claims.spec.json")
    for name, make in tables.items():
        claims |= make().claims(name)
    return claims


def write_paper(root: Path, tables: Tables) -> list[str]:
    """Refresh tables, references, claims.json, report.tex and report.pdf. Returns LaTeX warnings."""
    forget_results()
    paper, stored = root / "paper", root / "paper" / "claims.json"
    rows = {name: claim.row(root) for name, claim in all_claims(root, tables).items()}
    before = read_json(stored) if stored.exists() else {}
    text = build.fill_claims((paper / "report.md").read_text(encoding="utf-8"),
                             *({name: row["text"] for name, row in side.items()} for side in (before, rows)))
    text = build.refresh(text, tables, root)
    (paper / "report.md").write_text(text, encoding="utf-8")
    write_json(stored, rows)
    (paper / "report.tex").write_text(build.latex(text, paper), encoding="utf-8")
    return build.pdf(paper)


def problems_in_paper(root: Path, tables: Tables) -> list[str]:
    """Everything that is wrong with the numbers in report.md and report.tex."""
    forget_results()
    paper = root / "paper"
    text = (paper / "report.md").read_text(encoding="utf-8")
    problems = []
    rows = {}
    for name, claim in sorted(all_claims(root, tables).items()):
        try:
            rows[name] = claim.row(root)
        except ClaimError as error:
            problems.append(f"{name}: {error}")
    if read_json(paper / "claims.json") != rows:
        problems.append("claims.json is not what the results give; run: swefork paper")
    values = {name: row["text"] for name, row in rows.items()}
    problems += wrong_claims(text, values)
    problems += unbacked_numbers(text, values, read_json(paper / "not-claims.json"))
    if unused := sorted(set(rows) - set(TAG.findall(text))):
        problems.append(f"claims that the paper never uses: {unused}")
    problems += build.numbering_problems(text)
    try:
        if build.refresh(text, tables, root) != text:
            problems.append("a table or the list of references is out of date; run: swefork paper")
        if build.latex(text, paper) != (paper / "report.tex").read_text(encoding="utf-8"):
            problems.append("report.tex does not come from report.md; run: swefork paper")
    except (ClaimError, QuoteError, build.PaperError) as error:
        problems.append(f"the paper cannot be rebuilt: {error}")
    return problems


def old_repetition(root: Path) -> list[str]:
    """The analysis with the code of the freeze is started by hand. It must have seen the same turns and families."""
    now, then = (read_json(root / "results" / "analysis" / f"pilot-v1{kind}.json") for kind in ("", ".at-freeze"))
    return [] if all(now[key] == then.get(key) for key in ("turns", "excluded")) else [
        "pilot-v1.at-freeze.json was made from other turns or families; run: "
        "scripts/analyze_at_freeze.sh configs/experiments/pilot-v1.json"]


def old_ledger(root: Path) -> list[str]:
    """The ledger sums up a database that only the collecting machine has. It must cover every published request."""
    covered = read_json(root / "results" / "ledger.json")["last"]
    last = max((row["at"] for path in root.glob("results/live/*/calls.jsonl") for row in read_lines(path)), default="")
    return [f"results/ledger.json ends at {covered}, but the last request was at {last}; "
            "run on the machine that collected the turns: swefork ledger"
            ] if covered < last else []
