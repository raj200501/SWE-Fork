"""The paper is rebuilt from its source, and the gate notices every kind of drift."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from swefork.paper import build
from swefork.paper.claims import Claim
from swefork.paper.verify import all_claims, problems_in_paper, write_paper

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


def test_numbers_in_the_prose_follow_the_results(root):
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


@needs_pandoc
def test_building_again_after_new_results_leaves_no_problems(root, monkeypatch):
    monkeypatch.setattr(build, "pdf", lambda paper: [])
    (root / "r.json").write_text(json.dumps({"reuse": {"rate": 0.52, "low": 0.3, "high": 0.7}}))
    assert problems_in_paper(root, TABLES)
    write_paper(root, TABLES)
    assert problems_in_paper(root, TABLES) == []
    assert "Reuse was 52.0%<!--reuse-->" in (root / "paper" / "report.md").read_text()


def test_numbering():
    assert build.numbering_problems("## 1. A\n### 1.1 B\n## 2. C\n") == []
    assert build.numbering_problems("## 1. A\n## 3. C\n") and build.numbering_problems("**Table 1.** Never mentioned\n")
    assert build.numbering_problems("**Figure 2.** x\nFigure 2")


def test_rows_of_a_table_must_fit(tmp_path):
    with pytest.raises(build.PaperError, match="different length"):
        build.Table(["a", "b"], "ll", [["only one"]]).markdown("x", tmp_path)
