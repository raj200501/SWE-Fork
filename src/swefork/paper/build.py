"""From paper/report.md to paper/report.tex and paper/report.pdf.

report.md is the only source. Three kinds of blocks in it are written by this module: tables
with results, quotes from stored turns, and the list of references. Everything else is prose.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from swefork.paper.claims import TAG, Claim
from swefork.paper.quotes import quote

Cell = str | Claim
BLOCK = re.compile(r"(<!-- begin (?P<kind>[a-z]+)(?: (?P<name>[\w.-]+))? -->\n)(?P<body>.*?)(<!-- end -->)", re.DOTALL)
PLACE = re.compile(r"\{\{([a-z0-9][\w.:-]*)\}\}")  # Where a claim will stand.
CITE = re.compile(r"\[((?:[^\[\]\n]|\n(?!\n))+)\]\(#ref-([\w-]+)\)")  # The words may go on in the next line.
IMAGE = re.compile(r"^!\[[^\]]*\]\((?P<path>[^)\s]+)\)\n\n\*\*Figure \d+\.\*\* (?P<caption>.+)$", re.MULTILINE)
TABLE = re.compile(r"^\*\*Table \d+\.\*\* (?P<caption>.+)\n\n(?P<table>(?:^\|.*\n)+)", re.MULTILINE)

# LaTeX makes the list of references itself, and gives letters to the sections that follow it.
WORKS = "```{=latex}\n\\bibliographystyle{plainnat}\n\\bibliography{references}\n```\n\n"
APPENDIX = "```{=latex}\n\\appendix\n```\n\n"


class PaperError(ValueError):
    """The text breaks a rule that the two output formats depend on, or a program for them is missing."""


def _run(command: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
    if shutil.which(command[0]) is None:
        raise PaperError(f"{command[0]} is not installed (README.md says what the paper needs)")
    return subprocess.run(command, capture_output=True, text=True, **options)


@dataclass(frozen=True)
class Table:
    """A result table. ``align`` has one of l, c, r per column. Claim cells get names by position."""

    head: list[str]
    align: str
    rows: list[list[Cell]]

    def claims(self, name: str) -> dict[str, Claim]:
        return {f"t.{name}.{r}.{c}": cell for r, row in enumerate(self.rows, 1) for c, cell in enumerate(row, 1)
                if isinstance(cell, Claim)}

    def markdown(self, name: str, root: Path) -> str:
        marks = {"l": ":---", "c": ":---:", "r": "---:"}
        lines = [self.head, [marks[a] for a in self.align]]
        for r, row in enumerate(self.rows, 1):
            lines.append([f"{cell.text(root)}<!--t.{name}.{r}.{c}-->" if isinstance(cell, Claim) else cell
                          for c, cell in enumerate(row, 1)])
        if len({len(line) for line in lines}) != 1:
            raise PaperError(f"table {name}: rows of different length")
        return "".join("| " + " | ".join(line) + " |\n" for line in lines)


def references(bib: Path, cited: list[str]) -> str:
    """The cited works, in order of first use."""
    listed = _run(["pandoc", "-f", "bibtex", "-t", "csljson", str(bib)], check=True).stdout
    works = {row["id"]: row for row in json.loads(listed)}
    if missing := [key for key in cited if key not in works]:
        raise PaperError(f"not in {bib.name}: {missing}")
    lines = []
    for number, key in enumerate(cited, 1):
        work = works[key]
        names = [a.get("literal") or f"{a.get('given', '')} {a.get('family', '')}".strip() for a in work["author"]]
        who = names[0] + (" et al." if len(names) > 2 else f" and {names[1]}" if len(names) == 2 else "")
        year = work["issued"]["date-parts"][0][0]
        title = re.sub(r"</?span[^>]*>", "", work["title"])  # Marks of words whose case must stay as it is.
        lines.append(f'{number}. <a id="ref-{key}"></a>{who} ({year}). *{title}*. <{work["URL"]}>\n')
    return "".join(lines)


def fill_claims(text: str, before: Mapping[str, str], now: Mapping[str, str]) -> str:
    """Bring the numbers in the prose up to date, so that nobody has to type one.

    A new claim is written as ``{{name}}``. A number that is not what the results said when the
    paper was last built was changed by hand; it stays, and the checker complains about it.
    """
    def new(match: re.Match[str]) -> str:
        if match[1] not in now:
            raise PaperError(f"unknown claim {match[1]}")
        return f"{now[match[1]]}<!--{match[1]}-->"
    for name, old in before.items():
        if name in now and now[name] != old:
            text = text.replace(f"{old}<!--{name}-->", f"{now[name]}<!--{name}-->")
    return PLACE.sub(new, text)  # Last, because a new "54" also ends with an old "4".


def refresh(text: str, tables: Mapping[str, Callable[[], Table]], root: Path) -> str:
    """Write the generated blocks again."""
    cited = list(dict.fromkeys(key for _, key in CITE.findall(text)))

    def fill(match: re.Match[str]) -> str:
        if match["kind"] == "references":
            body = references(root / "paper" / "references.bib", cited)
        elif match["kind"] == "table" and match["name"] in tables:
            body = tables[match["name"]]().markdown(match["name"], root)
        elif match["kind"] == "quote":
            body = quote(root, match["name"])
        else:
            raise PaperError(f"unknown block {match['kind']} {match['name']}")
        return match[1] + body + match[5]
    return BLOCK.sub(fill, text)


def numbering_problems(text: str) -> list[str]:
    """LaTeX numbers figures, tables and sections itself, so the numbers in the text must be in order."""
    problems = []
    for kind in ("Figure", "Table"):
        defined = [int(n) for n in re.findall(rf"^\*\*{kind} (\d+)\.\*\*", text, re.MULTILINE)]
        if defined != list(range(1, len(defined) + 1)):
            problems.append(f"{kind}s are numbered {defined}")
        used = {int(n) for n in re.findall(rf"\b{kind}s? (\d+)\b", text)}
        if lost := used - set(defined):
            problems.append(f"no such {kind.lower()}: {sorted(lost)}")
        if unused := set(defined) - {int(n) for n in re.findall(rf"(?<!\*\*){kind}s? (\d+)\b", text)}:
            problems.append(f"{kind.lower()}s never mentioned in the text: {sorted(unused)}")
    sections = re.findall(r"^#{2,3} (\d+(?:\.\d+)?)\.? ", text, re.MULTILINE)
    expected, major, minor = [], 0, 0
    for name in sections:
        major, minor = (major, minor + 1) if "." in name else (major + 1, 0)
        expected.append(f"{major}.{minor}" if "." in name else str(major))
    if sections != expected:
        problems.append(f"sections are numbered {sections}")
    if lost_sections := set(re.findall(r"\bSections? (\d+(?:\.\d+)?)", text)) - set(sections):
        problems.append(f"no such section: {sorted(lost_sections)}")
    appendices = re.findall(r"^## Appendix ([A-Z])\. ", text, re.MULTILINE)
    if appendices != [chr(ord("A") + n) for n in range(len(appendices))]:
        problems.append(f"appendices are named {appendices}")
    if odd := set(re.findall(r"(?<!## )\bAppendix ([A-Z])\b", text)) ^ set(appendices):
        problems.append(f"appendices that do not exist or are never mentioned: {sorted(odd)}")
    if unlisted := set(re.findall(r"#ref-([\w-]+)", text)) - set(re.findall(r'id="ref-([\w-]+)"', text)):
        problems.append(f"not in the list of references: {sorted(unlisted)}")
    return problems


def _section(text: str, title: str, instead: str = "") -> tuple[str, str]:
    """Cut out one section. Returns its body and the text without it."""
    match = re.search(rf"^## {title}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    if match is None:
        raise PaperError(f"no section {title!r}")
    return match[1].strip(), text[:match.start()] + instead + text[match.end():]


def for_pandoc(text: str) -> str:
    """Our Markdown in the form that pandoc turns into the LaTeX we want. What follows the references is an appendix."""
    _, text = _section(text, "References", WORKS + APPENDIX if "\n## Appendix A. " in text else WORKS)
    abstract, text = _section(text, "Abstract")
    title = re.search(r"\A# (.+)\n", text)
    if title is None:
        raise PaperError("the first line must be the title")
    text = text[title.end():]
    byline, text = text.split("\n## ", 1)
    text = "## " + text
    text = re.sub(r"<!-- .*? -->\n?", "", text, flags=re.DOTALL)
    text = IMAGE.sub(lambda m: f"![{m['caption']}]({Path(m['path']).with_suffix('.pdf')})", text)
    text = TABLE.sub(lambda m: f"{m['table']}\n: {m['caption']}\n\n", text)
    text = re.sub(r"^(#{2,4}) (?:Appendix )?[A-Z\d]+(?:\.\d+)?\.? ", r"\1 ", text, flags=re.MULTILINE)
    text = re.sub(r"^#(#+ )", r"\1", text, flags=re.MULTILINE)

    def inline(part: str) -> str:
        part = TAG.sub(r"`\\claim{\1}`{=latex}", part)
        return CITE.sub(r"\1 [@\2]", part)

    def block(name: str, value: str) -> str:
        return f"{name}: |\n" + "".join(f"  {line}\n" for line in inline(value).splitlines())
    return (f"---\ntitle: {json.dumps(title[1])}\n" + block("author", byline.strip()) + block("abstract", abstract)
            + "---\n\n" + inline(text))


def latex(text: str, paper: Path) -> str:
    return _run(
        ["pandoc", "-f", "markdown-auto_identifiers+pipe_tables+raw_attribute", "-t", "latex", "--natbib",
         "--number-sections", "--columns=10000", f"--template={paper / 'template.tex'}",
         f"--lua-filter={paper / 'filter.lua'}"], input=for_pandoc(text), check=True).stdout


def pdf(paper: Path) -> list[str]:
    """Compile report.tex. Returns warnings that a reader of the PDF would notice."""
    same_bytes = {"SOURCE_DATE_EPOCH": "1798761600", "FORCE_SOURCE_DATE": "1"}
    done = _run(["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error", "-outdir=build", "report.tex"],
                cwd=paper, env=os.environ | same_bytes, check=False)
    log = (paper / "build" / "report.log").read_text(encoding="utf-8", errors="replace")
    if done.returncode != 0:
        errors = [line for line in log.splitlines() if line.startswith("!")]
        raise PaperError("LaTeX failed:\n" + "\n".join(errors)[:2000])
    (paper / "report.pdf").write_bytes((paper / "build" / "report.pdf").read_bytes())
    return [line for line in log.splitlines()
            if re.search(r"undefined|multiply defined|Overfull \\hbox \((?:[2-9]\d|\d{3,})", line)]
