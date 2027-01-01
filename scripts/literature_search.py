#!/usr/bin/env python3
"""The wide search behind the sentences "we found no earlier work that ..." (docs/RESEARCH_REVIEW.md, sections 1 and 7).

    python3 scripts/literature_search.py fetch  <folder>    titles and abstracts from four open databases, about an hour
    python3 scripts/literature_search.py screen <folder>    joins and filters them, and writes the reading lists

It needs no key and no package. ``fetch`` keeps every page that it has loaded, so it can be stopped and started again.
``screen`` writes ``lists/abstracts-N.txt`` (for reading word by word), ``lists/titles-N.txt`` (works with fewer points,
only to look for what the filter has missed) and ``lists/index.json`` with everything about every work.
"""
from __future__ import annotations

import argparse
import calendar
import gzip
import html
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------- what is fetched

ARXIV_SINCE, ACL_SINCE, OPENALEX_SINCE = date(2024, 1, 1), 2025, date(2025, 7, 1)
ARXIV_FIELDS = ["cs.SE", "cs.CL", "cs.AI", "cs.LG", "cs.HC", "cs.MA", "cs.CR", "cs.PL", "cs.IR"]
ARXIV_CODE = ["code", "coding", "codebase", "software", "programming", "repository", "repositories", "SWE",
              "developer", "developers"]
ARXIV_WHO = ["agent", "agents", "agentic", "assistant", "assistants", "LLM", "LLMs", "language model",
             "language models"]
OPENALEX_WORDS = [
    "coding agent", "coding agents", "code agent", "code agents", "agentic coding", "SWE-bench", "SWE agents",
    "software engineering agents", "coding assistant", "coding assistants", "vibe coding", "Claude Code"]
OPENREVIEW_TERMS = [
    "multi-turn coding agent", "coding agent user simulator", "simulated user software engineering agent",
    "counterfactual coding agent", "forking coding agent trajectory", "branching same state coding agent",
    "checkpoint replay coding agent intervention", "reminder instruction coding agent",
    "repeat instruction coding agent forgets", "instruction persistence coding agent",
    "rule compliance coding agent AGENTS.md", "project conventions coding agent compliance",
    "evolving requirements coding benchmark", "requirement change coding agent",
    "changing requirements software engineering agent", "user preference coding agent memory",
    "constraint retention long session coding", "standing instruction coding agent", "exception to rule coding agent",
    "scoped instruction coding agent", "instruction override update conflict coding agent",
    "instruction drift coding agent", "sycophancy coding agent", "misleading bug report coding agent",
    "wrong user hypothesis debugging agent", "user feedback coding agent intervention",
    "user message perturbation coding agent", "paired comparison coding agents nondeterminism",
    "run to run variance coding agent evaluation", "interactive software engineering benchmark",
    "conversational code generation benchmark", "iterative code refinement user feedback",
    "persistent workspace coding benchmark", "long horizon software evolution benchmark",
    "regression coding agent multi-turn", "underspecified software engineering clarification",
    "ask clarifying questions coding agent", "disclosure requirements user hidden benchmark coding",
    "generalize correction coding agent", "feedback generalization coding agent", "vibe coding benchmark multi-turn",
    "human agent collaboration coding benchmark", "context compaction coding agent rules",
    "coding agent sessions user corrections", "reward hacking coding benchmark verifier isolation"]

# ---------------------------------------------------------------- what is read

CODE = re.compile(
    r"\b(coding|codebases?|software|programm(er|ers|ing)|repositor(y|ies)|repository-level|SWE\w*|developers?|"
    r"pull requests?|bugs?|bug-\w+|debug\w*|vibe|code (agents?|assistants?|generation|edit\w*|review\w*|repair|models?|"
    r"LLMs?|synthesis|completion|changes?|quality|tasks?|benchmarks?|refactor\w*|migration|understanding|evolution|"
    r"maintenance)|source code|generated code|codex|claude code|cursor|copilot|issue resolution|issue resolving)\b",
    re.I)
WHO = re.compile(r"\b(agents?|agentic|assistants?|copilots?|LLMs?|language models?|GPT\w*|Claude|Gemini)\b", re.I)
# "Our code is available at ..." does not make a work one about code.
GIVES = re.compile(r"\b(available|releas\w+|open-?sourc\w+|accessible|hosted|found at|https?|github\.com|anonymous)\b",
                   re.I)
USER = re.compile(
    r"\b(users?|human-in-the-loop|human feedback|multi-?turn|multi-?session|multi-?round|conversation\w*|dialog\w*|"
    r"interactiv\w+|reminders?|remind\w*|instructions?|follow-?ups?|feedback|messages?|AGENTS\.md|CLAUDE\.md|rules?|"
    r"corrections?|requests?)\b", re.I)
GOALS = (r"(requirements?|instructions?|rules?|constraints?|preferences?|specifications?|specs?|goals?|intents?|"
         r"polic(y|ies)|conventions?)")
# Points for statement 1: one saved state, continued with two versions of what the user says, and a measure of chance.
FORKS = [(points, re.compile(words, re.I)) for points, words in [
    (3, r"\b(fork(s|ed|ing)?|branch(es|ed|ing)?|snapshots?|checkpoint\w*|rewind\w*|replay\w*|restor(e|es|ed|ing)|"
        r"resum(e|es|ed|ing)|rollback\w*|re-?run\w*)\b"),
    (3, r"\b(counterfactual\w*|causal\w*|interven\w+|minimal pairs?|paired|matched|controlled (experiment|study|"
        r"comparison|evaluation|manipulation)\w*|perturb\w*|ablat\w+|isolat(e|es|ed|ing)|held (fixed|constant))\b"),
    (2, r"\b(same|identical|shared|fixed|frozen) (\w+ )?(states?|prefix(es)?|contexts?|histor(y|ies)|"
        r"trajector(y|ies)|prompts?|messages?|start\w*|workspaces?|repository)\b"),
    (3, r"\b(remind\w*|restat\w*|repeat(ed|ing|s)? (the |an |its )?(\w+ )?(rules?|instructions?|constraints?|"
        r"messages?|prompts?|requests?)|re-?inject\w*|re-?stat\w*)\b"),
    (2, r"\b(multi-?turn|multi-?session|multi-?stage|conversation\w*|dialog\w*|interactiv\w+|interactions?|"
        r"user simulat\w+|simulated users?|sessions?|mid-\w+|follow-?ups?|long-horizon|turns?)\b"),
    (2, r"\b(noise|varianc\w+|variab\w+|non-?determin\w+|stochastic\w*|run-to-run|repeated (runs?|trials?|sampl\w+)|"
        r"A/A|placebo|control (condition|arm|group)s?|random seeds?)\b"),
    (2, r"\b(user'?s?|human|developer'?s?) (\w+ )?(messages?|feedback|instructions?|requests?|corrections?|turns?|"
        r"inputs?|prompts?|behaviou?rs?|hints?|interventions?|comments?)\b"),
    (2, r"\b(rules?|constraints?|preferences?|conventions?|instructions?|requirements?|guidelines?)\b.{0,80}\b("
        r"follow\w*|compl(y|ian\w+|ies)|adher\w+|persist\w*|ret(ain|ention)\w*|forg[eo]t\w*|drift\w*|decay\w*|"
        r"violat\w+|ignor\w+|lost|los(e|es|ing)|generali[sz]\w+)\b")]]
# Points for statement 2: a standing rule, a later exception for one place, and both sides measured.
EXCEPTIONS = [(points, re.compile(words, re.I)) for points, words in [
    (3, r"\b(exceptions?|overrid\w+|overrul\w+|supersed\w+|exempt\w*|carve-?outs?|scoped?|scopes|retract\w*|revok\w+|"
        r"rescind\w*|partial(ly)? (updat|chang|revis)\w+)\b"),
    (3, r"\b(evolv\w+|chang(e|es|ed|ing)|revis\w+|updat\w+|conflict\w*|contradict\w*|shift\w*|amend\w*|moving|"
        rf"dynamic\w*|new(er)?)\b.{{0,40}}\b{GOALS}\b"),
    (3, rf"\b{GOALS}\b.{{0,40}}\b(evolv\w+|chang(e|es|ed|ing)|revis\w+|updat\w+|conflict\w*|contradict\w*|shift\w*|"
        r"amend\w*|drift\w*|evolution)\b"),
    (2, r"\b(rules?|constraints?|conventions?|polic(y|ies)|preferences?|standing|persistent)\b"),
    (2, r"\b(multi-?turn|multi-?session|multi-?stage|multi-?round|sessions?|long-horizon|persist\w*|lifelong|"
        r"continual\w*|sequential\w*|iterativ\w+|incremental\w*|successive|over time|later|turns?|evolution\w*)\b"),
    (2, r"\b(benchmarks?|evaluat\w+|measur\w+|metrics?|test suites?)\b"),
    (2, r"\b(regress\w*|preserv\w+|unaffected|elsewhere|retain\w*|retention|backward|unchanged|still hold|"
        r"break\w* (existing|previous|earlier|prior)|over-?generali[sz]\w+|locali[sz]ed|side effects?)\b")]]
READ_FROM = {"forks": 5, "exceptions": 7}       # so many points, and the abstract is read
LOOK_FROM = 4                                   # so many points, and the title is read
# Somebody uploaded more than a thousand notes on single stars, written with a coding assistant, on one day.
STARS = re.compile(r"^Research note: .*(Gaia|TYC|BD[+-]|HD |solar|star|orbit|companion)", re.I)
READERS, TITLE_READERS, PASSAGE = 7, 2, 760


# ---------------------------------------------------------------- fetch

def get(url: str, pause: float, tries: int = 8) -> bytes:
    """One page. Waits after every request, and longer after a refusal."""
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "literature-search/1.0"})
            with urllib.request.urlopen(request, timeout=180) as answer:
                body = answer.read()
            time.sleep(pause)
            return body
        except OSError as problem:
            reason = problem.read()[:200] if isinstance(problem, urllib.error.HTTPError) else b""
            if b"Challenge" in reason:
                raise SystemExit(f"{url}: asks for a check against automated access, so we leave it alone") from None
            wait = min(120.0, pause * 2 ** (attempt + 1))
            print(f"  {problem} {reason!r}; again in {wait:.0f} s", flush=True)
            time.sleep(wait)
    raise SystemExit(f"no answer after {tries} tries: {url}")


def kept(path: Path, load: Callable[[], bytes]) -> bytes:
    if not path.exists():
        body = load()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    return path.read_bytes()


def query(base: str, **parameters: Any) -> str:
    return base + urllib.parse.urlencode(parameters, quote_via=urllib.parse.quote)


def fetch_arxiv(folder: Path, today: date) -> None:
    some = [" OR ".join(f'abs:"{w}"' if " " in w else f"abs:{w}" for w in words) for words in (ARXIV_CODE, ARXIV_WHO)]
    fields = " OR ".join(f"cat:{field}" for field in ARXIV_FIELDS)
    day = ARXIV_SINCE
    while day <= today:
        month_ends = day.replace(day=calendar.monthrange(day.year, day.month)[1])
        last = min(day + timedelta(days=30 if day < date(2025, 7, 1) else 9), month_ends)
        start, total = 0, 1
        while start < total:
            days = f"submittedDate:[{day:%Y%m%d}0000 TO {last:%Y%m%d}2359]"
            url = query("https://export.arxiv.org/api/query?", start=start, max_results=1000,
                        search_query=f"({fields}) AND ({some[0]}) AND ({some[1]}) AND {days}",
                        sortBy="submittedDate", sortOrder="ascending")
            page = folder / f"raw/arxiv/{day:%Y%m%d}-{last:%Y%m%d}.{start:05d}.xml"
            body = kept(page, lambda url=url: get(url, 3.2))
            total = int(re.search(rb"totalResults[^>]*>(\d+)", body)[1])
            if start < total and b"<entry>" not in body:        # The service sometimes sends an empty page.
                page.unlink()
                continue
            start += 1000
        print("arXiv", day, last, total, flush=True)
        day = last + timedelta(days=1)


def fetch_openreview(folder: Path) -> None:
    for number, term in enumerate(OPENREVIEW_TERMS):
        url = query("https://api2.openreview.net/notes/search?", term=term, type="terms", content="all", source="forum",
                    limit=200)
        kept(folder / f"raw/openreview/{number:02d}.json", lambda url=url: get(url, 3.0))
        print("OpenReview", term, flush=True)


def fetch_openalex(folder: Path, today: date) -> None:
    def span(word: str, first: date, last: date) -> None:
        page, total = 1, 1
        while (page - 1) * 200 < total:
            words = f'title_and_abstract.search:"{word}",from_publication_date:{first},to_publication_date:{last}'
            url = query("https://api.openalex.org/works?", filter=words, page=page, **{"per-page": 200},
                        select="id,doi,title,publication_date,abstract_inverted_index")
            path = folder / f"raw/openalex/{word.replace(' ', '_')}.{first:%Y%m%d}.{page:02d}.json"
            total = json.loads(kept(path, lambda url=url: get(url, 1.0)))["meta"]["count"]
            page += 1

    for word in OPENALEX_WORDS:
        first = OPENALEX_SINCE
        while first <= today:
            last = first.replace(day=calendar.monthrange(first.year, first.month)[1])
            span(word, first, last)
            first = last + timedelta(days=1)
        print("OpenAlex", word, flush=True)


# ---------------------------------------------------------------- screen

def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(text or "")).strip()


def found(folder: Path) -> Iterator[tuple[str, str, str, str, str]]:
    """Every entry of every source: its number there, title, abstract, date or venue, and link."""
    for path in sorted(folder.glob("raw/arxiv/*.xml")):
        for entry in re.findall(r"<entry>(.*?)</entry>", path.read_text(encoding="utf-8", errors="replace"), re.S):
            def tag(name: str, entry: str = entry) -> str:
                part = re.search(rf"<{name}[^>]*>(.*?)</{name}>", entry, re.S)
                return part[1] if part else ""
            number = re.sub(r"v\d+$", "", tag("id").rsplit("/abs/", 1)[-1])
            link = f"https://arxiv.org/abs/{number}"
            yield f"arxiv:{number}", tag("title"), tag("summary"), tag("published")[:10], link
    with gzip.open(folder / "raw/acl/abstracts.bib.gz", "rt", encoding="utf-8", errors="replace") as file:
        entries = re.split(r"\n(?=@\w+\{)", file.read())
    for entry in entries:
        def field(name: str, entry: str = entry) -> str:
            part = re.search(rf'\n\s*{name} = "(.*?)",?\n', entry, re.S)
            return part[1].replace("{", "").replace("}", "") if part else ""
        if field("year").isdigit() and int(field("year")) >= ACL_SINCE:
            url = field("url")
            yield "acl:" + url.rstrip("/").rsplit("/", 1)[-1], field("title"), field("abstract"), field("year"), url
    for path in sorted(folder.glob("raw/openreview/*.json")):
        for note in json.loads(path.read_text()).get("notes", []):
            number = note.get("forum") or note["id"]
            title, abstract, short, venue = (
                part.get("value") if isinstance(part := note["content"].get(name), dict) else part
                for name in ("title", "abstract", "TLDR", "venue"))
            yield (f"openreview:{number}", str(title or ""), f"{abstract or ''} {short or ''}", str(venue or ""),
                   f"https://openreview.net/forum?id={number}")
    for path in sorted(folder.glob("raw/openalex/*.json")):
        for work in json.loads(path.read_text()).get("results", []):
            where = work.get("abstract_inverted_index") or {}
            words = sorted((place, word) for word, places in where.items() for place in places)
            number, abstract = work.get("doi") or work["id"], " ".join(word for _, word in words)
            yield number, work.get("title") or "", abstract, work["publication_date"], number


def joined(folder: Path) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """Works with the same title are one work. The longest abstract counts."""
    counts: dict[str, set[str]] = {}
    works: dict[str, dict[str, Any]] = {}
    for number, title, abstract, when, url in found(folder):
        title, abstract = clean(title), clean(abstract)
        source = number.split(":")[0] if not number.startswith("http") else "openalex"
        counts.setdefault(source, set()).add(number)
        key = re.sub(r"[^a-z0-9]+", "", title.lower())
        if len(key) < 8:
            continue
        work = works.setdefault(key, {"title": title, "abstract": abstract, "date": when, "url": url, "ids": []})
        if number not in work["ids"]:
            work["ids"].append(number)
        work["abstract"] = max(work["abstract"], abstract, key=len)
    return {source: len(numbers) for source, numbers in counts.items()}, list(works.values())


def points(text: str, table: list[tuple[int, re.Pattern[str]]]) -> int:
    return sum(worth for worth, words in table if words.search(text))


def about_code(work: dict[str, Any]) -> bool:
    sentences = re.split(r"(?<=[.!?])\s+", work["abstract"])
    text = work["title"] + ". " + " ".join(s for s in sentences if not (GIVES.search(s) and len(s) < 260))
    return bool(CODE.search(text) and WHO.search(text))


def passage(abstract: str) -> str:
    """The sentences with the most points, in their order, if the abstract is long."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(\[0-9])", abstract) if s.strip()]
    if sum(map(len, sentences)) <= PASSAGE:
        return " ".join(sentences)
    own = re.compile(r"\b(we|our|this (paper|work)|introduc\w+|propos\w+)\b", re.I)
    def worth(place: int) -> float:
        text = sentences[place]
        return max(points(text, FORKS), points(text, EXCEPTIONS)) + (0.5 if own.search(text) else 0)
    chosen: set[int] = set()
    length = 0
    for place in sorted(range(len(sentences)), key=lambda place: -worth(place)):
        if chosen and length + len(sentences[place]) > PASSAGE:
            continue
        chosen.add(place)
        length += len(sentences[place])
        if length > PASSAGE - 120:
            break
    return " ".join(("" if place - 1 in chosen or place == 0 else "… ") + sentences[place][:PASSAGE]
                    for place in sorted(chosen))


def screen(folder: Path) -> dict[str, Any]:
    counts, works = joined(folder)
    ours = [work for work in works if about_code(work) and not STARS.search(work["title"])]
    for work in ours:
        text = f"{work['title']}. {work['abstract']}"
        work["points"] = {"forks": points(text, FORKS), "exceptions": points(text, EXCEPTIONS)}
        work["read"] = ((work["points"]["forks"] >= READ_FROM["forks"] and bool(USER.search(text)))
                        or work["points"]["exceptions"] >= READ_FROM["exceptions"])
    abstracts = [work for work in ours if work["read"]]
    titles = [work for work in ours if not work["read"] and max(work["points"].values()) >= LOOK_FROM]
    lists = folder / "lists"
    lists.mkdir(exist_ok=True)
    index = {}
    for letter, chosen, readers, seed in (("W", abstracts, READERS, 20270101), ("T", titles, TITLE_READERS, 20270102)):
        random.Random(seed).shuffle(chosen)
        numbered = {f"{letter}{number}": work for number, work in enumerate(chosen, 1)}
        index |= numbered
        for reader in range(readers):
            mine = list(numbered.items())[reader::readers]
            lines = [f"{number}. {work['title']} ({work['date'][:10]})\n{passage(work['abstract'])}\n" if letter == "W"
                     else f"{number}. {work['title'][:150]}" for number, work in mine]
            name = "abstracts" if letter == "W" else "titles"
            (lists / f"{name}-{reader + 1}.txt").write_text("\n".join(lines))
    (lists / "index.json").write_text(json.dumps(index))
    return {"entries": counts, "works": len(works), "about_code_and_agents": len(ours),
            "abstracts_to_read": len(abstracts), "titles_to_read": len(titles)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["fetch", "screen"])
    parser.add_argument("folder", type=Path)
    asked = parser.parse_args()
    if asked.step == "fetch":
        today = date.today()
        kept(asked.folder / "raw/acl/abstracts.bib.gz",
             lambda: get("https://aclanthology.org/anthology+abstracts.bib.gz", 1.0))
        fetch_arxiv(asked.folder, today)
        fetch_openreview(asked.folder)
        fetch_openalex(asked.folder, today)
    else:
        print(json.dumps(screen(asked.folder), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
