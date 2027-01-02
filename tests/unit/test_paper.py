"""The paper is rebuilt from its source, and the gate notices every kind of drift."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from swefork.checkpoints import Store
from swefork.families import load_families
from swefork.judges import Verdict
from swefork.paper import build
from swefork.paper.claims import Claim
from swefork.paper.quotes import QuoteError, quote, wrong
from swefork.paper.verify import all_claims, old_ledger, old_repetition, problems_in_paper, write_paper
from swefork.sandbox.tree import File, Tree
from swefork.util.jsonio import write_json

PAPER = Path(__file__).parents[2] / "paper"
TEXT = """# A title

Someone. <https://example.org>

## Abstract

Reuse was 41.7%<!--reuse--> in [Work](#ref-work).

## 1. Introduction

See Figure 1, Table 1 and Section 2. All models were tested.

![tree](figures/tree.png)

**Figure 1.** The tree.

**Table 1.** Results.

<!-- begin table main -->
<!-- end -->

## 2. End

## References

<!-- begin references -->
<!-- end -->
"""
TABLES = {"main": lambda: build.Table(["Model", "Reuse"], "lr",
                                      [["Some model", Claim("r.json", "reuse", "percent_ci")]])}

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc is not installed")


@pytest.fixture
def root(tmp_path):
    """A consistent little paper."""
    paper = tmp_path / "paper"
    paper.mkdir()
    for name in ("template.tex", "filter.lua"):
        shutil.copy(PAPER / name, paper / name)
    (tmp_path / "r.json").write_text(json.dumps({"reuse": {"rate": 10 / 24, "low": 0.2447, "high": 0.6117}}))
    spec = {"reuse": {"file": "r.json", "at": "reuse/rate", "as": "percent"}}
    (paper / "claims.spec.json").write_text(json.dumps(spec))
    (paper / "not-claims.json").write_text("{}")
    (paper / "references.bib").write_text(
        "@misc{work, title={{A Work on SWE}}, author={Ann Bee and Cee Dee and Eff Gee}, year={2026}, url={https://x.org}}")
    text = build.refresh(TEXT, TABLES, tmp_path)
    (paper / "report.md").write_text(text)
    (paper / "report.tex").write_text(build.latex(text, paper))
    claims = {name: claim.row(tmp_path) for name, claim in all_claims(tmp_path, TABLES).items()}
    (paper / "claims.json").write_text(json.dumps(claims))
    return tmp_path


@needs_pandoc
def test_the_words_of_a_citation_may_be_broken_over_two_lines(root):
    source = TEXT.replace("[Work](#ref-work)", "[a work with\na long name](#ref-work)")
    text = build.refresh(source, TABLES, root)
    assert '1. <a id="ref-work"></a>Ann Bee et al. (2026).' in text
    assert re.search(r"a work with\s+a long name\s+\\citep\{work\}", build.latex(text, root / "paper"))


@needs_pandoc
def test_a_consistent_paper_has_no_problems(root):
    assert problems_in_paper(root, TABLES) == []
    text = (root / "paper" / "report.md").read_text()
    assert "| Some model | 41.7% [24.5, 61.2]<!--t.main.1.2--> |" in text
    assert '1. <a id="ref-work"></a>Ann Bee et al. (2026). *A Work on SWE*. <https://x.org>' in text
    tex = (root / "paper" / "report.tex").read_text()
    for piece in (r"41.7\%\claim{reuse}", r"Work \citep{work}", r"\includegraphics[width=\linewidth]{figures/tree.pdf}",
                  r"\caption{Results.}", r"\section{Introduction}", r"\claim{t.main.1.2}"):
        assert piece in tex
    assert "Figure 1." not in tex.replace("See Figure 1", ""), "LaTeX adds the numbers itself"


@needs_pandoc
@pytest.mark.parametrize(("file", "old", "new", "complaint"), [
    ("paper/report.md", "Reuse was 41.7%", "Reuse was 42.7%", "the text says"),
    ("paper/report.md", "All models", "All 9 models", "'9' in"),
    ("paper/report.md", "41.7% [24.5, 61.2]<!--t.main.1.2-->", "99.9% [24.5, 61.2]<!--t.main.1.2-->", "out of date"),
    ("paper/report.md", "See Figure 1", "See Figure 3", "no such figure"),
    ("paper/report.md", "Section 2", "Section 5", "no such section"),
    ("paper/report.md", "[Work](#ref-work)", "[Work] (#ref-other)", "not in the list of references: ['other']"),
    ("paper/report.md", "<!--reuse-->", "", "never uses"),
    ("paper/report.tex", "All models", "No models", "does not come from report.md"),
    ("paper/claims.json", "41.7%\"", "41.9%\"", "claims.json is not"),
    ("r.json", "0.4166", "0.5166", "claims.json is not"),
    ("r.json", "\"reuse\"", "\"other\"", "has nothing at")])
def test_every_kind_of_drift_is_found(root, file, old, new, complaint):
    path = root / file
    assert old in path.read_text()
    path.write_text(path.read_text().replace(old, new, 1))
    assert complaint in "\n".join(problems_in_paper(root, TABLES))


def test_numbers_in_the_prose_follow_the_results():
    """A claim is written by name, and its number is brought up to date when the results change."""
    now = {"reuse": "41.7%", "pairs": "24"}
    text = build.fill_claims("Reuse was {{reuse}} in {{pairs}} pairs.", {}, now)
    assert text == "Reuse was 41.7%<!--reuse--> in 24<!--pairs--> pairs."
    later = {"reuse": "52.0%", "pairs": "24"}
    assert build.fill_claims(text, now, later) == "Reuse was 52.0%<!--reuse--> in 24<!--pairs--> pairs."
    by_hand = text.replace("41.7%", "99.9%")
    assert build.fill_claims(by_hand, now, later) == by_hand, "left alone, so that the checker can complain"
    with pytest.raises(build.PaperError, match="unknown claim"):
        build.fill_claims("{{typo}}", {}, now)
    assert build.fill_claims("{{pairs}}", {"pairs": "4"}, {"pairs": "54"}) == "54<!--pairs-->", "and not 554"


@needs_pandoc
def test_numbers_on_the_front_page_are_filled_in_and_checked_as_well(root, monkeypatch):
    monkeypatch.setattr(build, "pdf", lambda paper: [])
    page = root / "README.md"
    page.write_text("# Code\n\nNeeds Python 3.12.\n\n## Results\n\nReuse was {{reuse}}.\n\n<!-- begin table main -->\n"
                    "<!-- end -->\n\n## More\n\n12 files\n")
    write_paper(root, TABLES)
    good = page.read_text()
    assert "Reuse was 41.7%<!--reuse-->." in good and "41.7% [24.5, 61.2]<!--t.main.1.2-->" in good
    assert problems_in_paper(root, TABLES) == []
    for old, new, complaint in (("41.7%<!--reuse-->", "51.7%<!--reuse-->", "README.md, line 7: reuse is '41.7%'"),
                                ("Reuse was", "In 24 turns, reuse was", "README.md, line 7: '24' in"),
                                ("Some model", "Another model", "README.md, a table is out of date")):
        page.write_text(good.replace(old, new))
        assert [p for p in problems_in_paper(root, TABLES) if p.startswith(complaint)], complaint


def test_a_missing_program_is_named(monkeypatch):
    monkeypatch.setenv("PATH", "/nowhere")
    with pytest.raises(build.PaperError, match="pandoc is not installed"):
        build.latex(TEXT, PAPER)


def test_the_repetition_with_the_frozen_code_must_have_seen_the_same_turns(tmp_path):
    def store(name: str, **row: object) -> None:
        (tmp_path / "results" / "analysis").mkdir(parents=True, exist_ok=True)
        (tmp_path / "results" / "analysis" / f"{name}.json").write_text(json.dumps(row))

    store("pilot-v1", turns=74, excluded={"a": "unfair"}, scored_turns=70)
    store("pilot-v1.at-freeze", turns=74, excluded={"a": "unfair"}, scored_turns=69)
    assert old_repetition(tmp_path) == []
    for other in ({"turns": 67, "excluded": {"a": "unfair"}}, {"turns": 74, "excluded": {}}, {"turns": 74}):
        store("pilot-v1.at-freeze", **other)
        assert "other turns or families" in old_repetition(tmp_path)[0]


@needs_pandoc
def test_building_again_after_new_results_leaves_no_problems(root, monkeypatch):
    monkeypatch.setattr(build, "pdf", lambda paper: [])
    (root / "r.json").write_text(json.dumps({"reuse": {"rate": 0.52, "low": 0.3, "high": 0.7}}))
    assert problems_in_paper(root, TABLES)
    write_paper(root, TABLES)
    assert problems_in_paper(root, TABLES) == []
    assert "Reuse was 52.0%<!--reuse-->" in (root / "paper" / "report.md").read_text()


@pytest.fixture
def stored_turn(root):
    """One turn of an experiment, as far as quotes need it."""
    live = root / "results" / "live" / "trial"
    tree = Store(live / "store").put_tree(Tree({"workspace/app/mail.py": File(
        b"import x\n\n\ndef digest(day):\n    limit = 20\n    return day\n\n\ndef other():\n"
        b"    return '" + b"x" * 90 + b"'\n")}))
    record = {"conversation": [{"role": "user", "parts": [{"text": "Add a mail with 20 lines.\n\nThanks!"},
                                                          {"text": "Use `mail.py` for it. No more than 20.5 kB."}]},
                               {"role": "model", "parts": [{"text": "A mail.\n\nWait, how long?", "thought": True}]},
                               {"role": "model", "parts": [{"text": "I look first."}, *(
                                   {"functionCall": {"name": name, "args": args}} for name, args in [
                                       ("run_bash", {"command": "git status"}), ("read_file", {"path": "git.md"}),
                                       ("run_bash", {"command": "ls"}), ("run_bash", {"command": "git diff"})])]}],
              "submissions": [{"summary": "Added the mail.", "tree": tree}]}
    (live / "attempts" / "m").mkdir(parents=True)
    (live / "attempts" / "m" / "f.r1.t1.json").write_text(json.dumps(record))
    turn = "trial/m/f.r1.t1"
    (root / "paper" / "quotes.json").write_text(json.dumps({
        "user": {"turn": turn, "show": "message"}, "agent": {"turn": turn, "show": "handover"},
        "thanks": {"turn": turn, "show": "message", "from": "Thanks"},
        "greeting": {"turn": turn, "show": "message", "from": "Hi"},
        "size": {"turn": turn, "show": "message", "sentence": "No more"},
        "place": {"turn": turn, "show": "message", "sentence": "Use"},
        "no sentence": {"turn": turn, "show": "message", "sentence": "more than"},
        "idea": {"turn": turn, "show": "thought", "from": "Wait"},
        "no idea": {"turn": turn, "show": "thought", "from": "I look"},
        "git": {"turn": turn, "show": "commands", "with": "git"},
        "rm": {"turn": turn, "show": "commands", "with": "rm"},
        "code": {"turn": turn, "show": "file", "path": "app/mail.py", "from": "def digest", "lines": 3},
        "inner": {"turn": turn, "show": "file", "path": "app/mail.py", "from": "limit", "lines": 2},
        "wide": {"turn": turn, "show": "file", "path": "app/mail.py", "from": "def other", "lines": 2},
        "typo": {"turn": turn, "show": "file", "path": "app/mail.py", "from": "def nothing", "lines": 3}}))
    return live / "attempts" / "m" / "f.r1.t1.json"


@needs_pandoc
def test_quotes_are_copied_from_the_results(root, stored_turn):
    assert quote(root, "user") == (
        "> Add a mail with 20 lines.\n>\n> Thanks!\n>\n> Use `mail.py` for it. No more than 20.5 kB.\n")
    assert quote(root, "size") == "> No more than 20.5 kB.\n" and quote(root, "place") == "> Use `mail.py` for it.\n"
    assert quote(root, "agent") == "> Added the mail.\n"
    assert quote(root, "code") == "```\ndef digest(day):\n    limit = 20\n    return day\n```\n"
    assert quote(root, "thanks") == "> Thanks!\n"
    assert quote(root, "idea") == "> Wait, how long?\n"
    assert quote(root, "git") == "```\ngit status\ngit diff\n```\n"
    assert quote(root, "inner") == "```\nlimit = 20\nreturn day\n```\n"
    for name, problem in [("typo", "0 lines start with"), ("greeting", "0 paragraphs start"), ("rm", "no command"),
                          ("no sentence", "0 sentences start"),
                          ("no idea", "0 paragraphs start"), ("wide", "too long for the page")]:
        with pytest.raises(QuoteError, match=problem):
            quote(root, name)


def test_failed_checks_are_quoted_with_what_was_seen_and_wanted():
    def check(judge: str, expected: object) -> SimpleNamespace:
        return SimpleNamespace(judge=judge, expected=expected)

    attempt = SimpleNamespace(
        family=SimpleNamespace(checks={"b.unit": check("equals", ["3.8 C"]), "a.fails": check("raises", "KeyError")}),
        first=SimpleNamespace(grade=SimpleNamespace(violations={"b.unit", "a.fails"}), verdicts={
            "b.unit": Verdict("b.unit", False, "ok", ["38.9 F"]), "a.fails": Verdict("a.fails", False, "timeout")}))
    unit = "b.unit\n  saw     ['38.9 F']\n  wanted  ['3.8 C']\n"
    assert wrong(attempt, "b.unit", "x") == f"```\n{unit}```\n"
    assert wrong(attempt, None, "x") == f"```\na.fails\n  saw     timeout\n  wanted  raises 'KeyError'\n{unit}```\n"
    with pytest.raises(QuoteError, match="x: no such failed check"):
        wrong(attempt, "c", "x")


@needs_pandoc
def test_a_changed_quote_is_found_and_its_numbers_need_no_claim(root, stored_turn, monkeypatch):
    monkeypatch.setattr(build, "pdf", lambda paper: [])
    report = root / "paper" / "report.md"
    blocks = "".join(f"<!-- begin quote {name} -->\n<!-- end -->\n\n" for name in ("user", "code"))
    report.write_text(report.read_text().replace("## 2. End\n", f"## 2. End\n\nThe user said:\n\n{blocks}"))
    write_paper(root, TABLES)
    assert problems_in_paper(root, TABLES) == []
    tex = (root / "paper" / "report.tex").read_text()
    assert r"\begin{quote}" in tex and "limit = 20" in tex and r"\begin{verbatim}" in tex
    good = report.read_text()
    report.write_text(good.replace("limit = 20", "limit = 30"))
    assert "out of date" in "\n".join(problems_in_paper(root, TABLES))
    report.write_text(good)
    stored_turn.write_text(stored_turn.read_text().replace("20 lines", "50 lines"))
    assert "out of date" in "\n".join(problems_in_paper(root, TABLES))


@needs_pandoc
def test_quotes_from_a_task_family(root):
    (root / "fixtures").symlink_to(PAPER.parent / "fixtures")
    family, = load_families(root / "fixtures" / "families", ["helpdesk_portal"])
    probe = "digest_notes"
    (root / "paper" / "quotes.json").write_text(json.dumps({name: {"family": family.slug} | show for name, show in {
        "rule": {"part": "t2_rule"}, "asked": {"answer": True}, "probe": {"probes": "PROBES = {", "lines": 1},
        "checks": {"checks": probe}, "typo": {"checks": "typo"}}.items()}))
    assert quote(root, "rule") == f"> {family.parts['t2_rule']}\n"
    assert quote(root, "asked") == f"> {family.rules_with_role('detail')[0].answer}\n"
    assert quote(root, "probe") == "```\nPROBES = {\n```\n"
    shown = quote(root, "checks")
    for check in family.checks.values():
        assert (f"{check.id} ({check.binding.rule}, {check.binding.scope})\n" in shown) == (check.probe == probe)
    with pytest.raises(QuoteError, match="no check uses the probe 'typo'"):
        quote(root, "typo")


@needs_pandoc
def test_sections_after_the_references_are_an_appendix(root, monkeypatch):
    monkeypatch.setattr(build, "pdf", lambda paper: [])
    report, good = root / "paper" / "report.md", (root / "paper" / "report.md").read_text()
    tex = (root / "paper" / "report.tex").read_text()
    assert r"\bibliography{references}" in tex and r"\appendix" not in tex
    report.write_text(good.replace("Section 2.", "Section 2 and Appendix A.") + "\n## Appendix A. Messages\n\nAll.\n")
    write_paper(root, TABLES)
    assert problems_in_paper(root, TABLES) == []
    tex = (root / "paper" / "report.tex").read_text()
    order = [tex.index(piece) for piece in (r"\section{End}", r"\bibliography{references}", r"\appendix",
                                            r"\section{Messages}", "All.")]
    assert order == sorted(order)
    for old, new, complaint in [("and Appendix A", "", "never mentioned: ['A']"),
                                ("and Appendix A", "and Appendix A or Appendix B", "never mentioned: ['B']"),
                                ("## Appendix A", "## Appendix B", "appendices are named ['B']")]:
        assert complaint in "\n".join(build.numbering_problems(report.read_text().replace(old, new)))


def test_numbering():
    assert build.numbering_problems("## 1. A\n### 1.1 B\n## 2. C\n") == []
    assert build.numbering_problems("## 1. A\n## 3. C\n") and build.numbering_problems("**Table 1.** Never mentioned\n")
    assert build.numbering_problems("**Figure 2.** x\nFigure 2")


def printed(head, align, rows):
    """What LaTeX gets for one table."""
    before, _, rest = TEXT.partition("<!-- begin table main -->\n")
    text = before + build.Table(head, align, rows).markdown("x", PAPER) + rest.partition("<!-- end -->\n")[2]
    return build.latex(text, PAPER).partition(r"\begin{figure}")[2]


@needs_pandoc
def test_a_table_gets_the_form_that_its_size_needs():
    small = printed(["Model", "Share"], "lr", [["Some model", "4%"]])
    assert r"\begin{tabular}{@{}lr@{}}" in small and r"\small" in small and "longtable" not in small
    sentence = "Notes that were meant for the team alone are never shown to a customer. " * 2
    wide = printed(["Family", "Rule", "Lines"], "llr", [["`some_very_long_family_name`", sentence, "4"]])
    assert re.search(r"\{@\{\}l>\{.*?\}p\{0\.\d+\\linewidth\}r@\{\}\}", wide) and r"\footnotesize" in wide
    tall = printed(["Family", "Rule", "Lines"], "llr", [["`some_very_long_family_name`", sentence, "4"]] * 40)
    assert r"\begin{longtable}" in tall and r"\begin{table}" not in tall
    assert len(re.findall(r"Family & \\parbox\[b\]\{\\linewidth\}\{\\raggedright Rule\} & Lines", tall)) == 2
    assert r"\endfirsthead" in tall and r"\endhead" in tall


@needs_pandoc
def test_the_heading_of_a_group_of_rows_spans_the_table():
    rows = [["**Reminder (first: without, second: with)**", ""], ["Gemma 4 26B", "4"],
            ["**Repeat**", ""], ["Gemma 4 31B", "5"]]
    text = printed(["Model", "Pairs"], "lr", rows)
    first, second = re.findall(r"(\\addlinespace\[4pt\]\n)?\\multicolumn\{2\}\{@\{\}l\}\{\\textbf\{(Re\w+)", text)
    assert first == ("", "Reminder") and second[0] and second[1] == "Repeat", "room above every group but the first"


def test_rows_of_a_table_must_fit(tmp_path):
    with pytest.raises(build.PaperError, match="different length"):
        build.Table(["a", "b"], "ll", [["only one"]]).markdown("x", tmp_path)


def test_the_ledger_covers_every_published_request(tmp_path):
    calls = tmp_path / "results/live/pilot/calls.jsonl"
    calls.parent.mkdir(parents=True)
    calls.write_text('{"at": "2027-01-01T10:00:00Z"}\n{"at": "2027-01-01T12:00:00Z"}\n')
    write_json(tmp_path / "results/ledger.json", {"last": "2027-01-01T12:00:00Z"})
    assert old_ledger(tmp_path) == []
    write_json(tmp_path / "results/ledger.json", {"last": "2027-01-01T11:59:59Z"})
    assert "the last request was at 2027-01-01T12:00:00Z" in old_ledger(tmp_path)[0]
