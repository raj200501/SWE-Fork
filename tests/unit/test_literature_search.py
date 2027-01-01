"""The wide literature search: what it joins, what it puts on the reading lists, and that it can be stopped."""
from __future__ import annotations

import gzip
import importlib.util
import json
from datetime import date
from itertools import pairwise
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ("<entry><id>http://arxiv.org/abs/{number}v2</id><published>2026-10-01T00:00:00Z</published>"
         "<title>{title}</title><summary>{abstract}</summary></entry>")
FORKED = ("We continue a coding agent from the same saved state with two versions of the user's message and repeat "
          "the identical message as a control for noise.")
EXCEPTION = ("A benchmark of coding agents in multi-turn sessions. A rule holds until a later exception changes the "
             "requirements for one part, and tests measure what is preserved elsewhere.")


@pytest.fixture
def search() -> ModuleType:
    spec = importlib.util.spec_from_file_location("literature_search", ROOT / "scripts/literature_search.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    for source in ("arxiv", "acl", "openreview", "openalex"):
        (tmp_path / "raw" / source).mkdir(parents=True)
    (tmp_path / "raw/arxiv/a.xml").write_text("<feed>" + "".join(ENTRY.format(**entry) for entry in (
        {"number": "2610.00001", "title": "Forking a\n  Coding Agent", "abstract": FORKED},
        {"number": "2610.00002", "title": "Stars &amp; Agents", "abstract": "An agent finds stars. Our code is "
         "available at https://example.org, and the user gives feedback in a multi-turn dialogue with reminders."},
        {"number": "2610.00003", "title": "A Coding Agent for Tests", "abstract": "A controlled study of an LLM "
         "that writes software, with a checkpoint of its weights."})) + "</feed>")
    with gzip.open(tmp_path / "raw/acl/abstracts.bib.gz", "wt") as file:
        for year, title in (("2026", "Exceptions for {C}oding Agents"), ("2019", "An Old Coding Agent")):
            file.write(f'\n@inproceedings{{x{year},\n    title = "{title}",\n    year = "{year}",\n'
                       f'    url = "https://aclanthology.org/{year}.x-1/",\n    abstract = "{EXCEPTION}",\n}}\n')
    (tmp_path / "raw/openreview/00.json").write_text(json.dumps({"notes": [
        {"id": "n1", "forum": "f1", "content": {"title": {"value": "FORKING A CODING AGENT"},
                                                "abstract": {"value": "Short."}, "venue": {"value": "ICLR 2027"}}}]}))
    places = {"Claude": [0], "Code": [1], "obeys": [2], "a": [3], "rule.": [4]}
    (tmp_path / "raw/openalex/a.json").write_text(json.dumps({"results": [
        {"id": "https://openalex.org/W1", "doi": None, "title": "Rules for Claude Code",
         "publication_date": "2026-11-01", "abstract_inverted_index": places}]}))
    return tmp_path


def test_the_same_work_from_two_sources_is_one_work(search: ModuleType, folder: Path) -> None:
    counts, works = search.joined(folder)
    assert counts == {"arxiv": 3, "acl": 1, "openreview": 1, "openalex": 1}
    forked = next(work for work in works if work["title"] == "Forking a Coding Agent")
    assert forked["ids"] == ["arxiv:2610.00001", "openreview:f1"] and forked["abstract"] == FORKED
    assert next(work for work in works if work["title"][:5] == "Rules")["abstract"] == "Claude Code obeys a rule."


def test_the_reading_lists(search: ModuleType, folder: Path) -> None:
    result = search.screen(folder)
    assert result == {"entries": {"arxiv": 3, "acl": 1, "openreview": 1, "openalex": 1}, "works": 5,
                      "about_code_and_agents": 4, "abstracts_to_read": 2, "titles_to_read": 1}
    lists = {path.name: path.read_text() for path in (folder / "lists").glob("*.txt")}
    read = "".join(text for name, text in lists.items() if name.startswith("abstracts"))
    assert "Forking a Coding Agent" in read and "Exceptions for Coding Agents" in read and FORKED in read
    # Code that is only given away does not make a work one about code, and a rule alone is too little.
    assert "Stars" not in "".join(lists.values()) and "Rules for" not in "".join(lists.values())
    index = json.loads((folder / "lists/index.json").read_text())
    assert sorted(number[0] for number in index) == ["T", "W", "W"]


def test_a_page_that_is_there_is_not_asked_for_again(search: ModuleType, tmp_path: Path) -> None:
    asked = []
    page = tmp_path / "raw/x/page.json"
    assert search.kept(page, lambda: asked.append(1) or b"{}") == b"{}"
    assert search.kept(page, lambda: asked.append(2) or b"[]") == b"{}" and asked == [1]


def test_every_day_is_asked_for_exactly_once(
        search: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    urls: list[str] = []
    def answer(url: str, pause: float) -> bytes:
        assert pause >= 3, "arXiv asks for three seconds between two requests"
        urls.append(url)
        return b"<feed><opensearch:totalResults>1</opensearch:totalResults><entry></entry></feed>"
    monkeypatch.setattr(search, "get", answer)
    search.fetch_arxiv(tmp_path, date(2025, 8, 14))
    spans = [url.split("submittedDate%3A%5B")[1].split("%5D")[0].split("0000%20TO%20") for url in urls]
    days = [(date.fromisoformat(first), date.fromisoformat(last[:8])) for first, last in spans]
    assert days[0][0] == date(2024, 1, 1) and days[-1][1] >= date(2025, 8, 14)
    assert all((after[0] - before[1]).days == 1 for before, after in pairwise(days))
