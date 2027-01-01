"""Reduce a message to the words its author chose, and mask text that leaves the corpus folder.

Detectors must not fire on words the person only pasted: quotes, code, logs, links, platform templates and
above all the memory blocks that some platforms inject, which can hold private preferences.
"""
from __future__ import annotations

import html
import re
from collections import Counter
from itertools import groupby

from swefork.util.redact import redact

MEMORIES = re.compile(r"<(memories|repository_memories)\b.*?(?:</\1>|\Z)", re.S | re.I)
AGENT = re.compile(r"(?<![\w.`/])@(?:copilot|claude|codex)\b(?:\[agent\]|\s?\+[\w.-]+)?", re.I)
# The opening of well-known benchmark prompts. Nobody typed those as part of their own work.
BENCHMARK = re.compile(r"<uploaded_files>|I've uploaded a (?:code|python) repository in the directory|<pr_description>"
                       r"|Consider the following PR description|<problem_statement>|/testbed\b", re.I)

# The signature line of a comment that a program wrote, although a person's account posted it.
_SIGNED = re.compile(r"^[\W_]*(?:this (?:comment|review|message|task|request) (?:was|is|has been) )?"
                     r"(?:auto(?:matically)?[- ]?)?(?:generated|created|posted|written) (?:by|with|using|from) .{0,60}"
                     r"\b(?:claude|copilot|codex|gemini|chatgpt|ai|llm|bot|workflow|agent)\b", re.I | re.M)

_BLOCKS = re.compile(r"<!--.*?(?:-->|\Z)|<details\b.*?(?:</details>|\Z)", re.S | re.I)
_FENCES = re.compile(r"^[ \t]*(?P<mark>`{3,}|~{3,}).*?(?:^[ \t]*(?P=mark)[`~]*[ \t]*$|\Z)", re.S | re.M)
_QUOTES = re.compile(r"^[ \t]*>.*$", re.M)
_TAGS = re.compile(r"</?[a-z][a-z0-9-]*(?:\s[^<>]*)?/?>", re.I)
_MARKDOWN_LINK = re.compile(r"!?\[([^\]\n]*)\]\([^)\s]*\)")
_LINK = re.compile(r"(?:https?://|www\.|github\.com/)[^\s<>)\]]+", re.I)
_INLINE_CODE = re.compile(r"`[^`\n]+`")
_MACHINE_LINES = re.compile(
    r"^[ \t]*(?:\[?\d{4}-\d\d-\d\d[T ]\d\d:\d\d|\[?\d\d:\d\d:\d\d|at [\w.$<>]+ ?\(|File \".*\", line \d|Traceback \("
    r"|npm (?:err!|error|warn)|##\[|error(?:\[\w+\]| TS\d+|:)|warning:|fatal:|FAIL(?:ED)?\b|PASS(?:ED)?\b|\$ |\+ |\|"
    r"|[-=_]{3,}|\S*[/\\]\S*[:(]\d+\b|EXEC :|e: file:|info: rule|hint:|= (?:note|help):|\w*(?:Error|Exception): "
    r"|(?:\([\w.-]+\) ?)?[\w.-]+@[\w.-]+:\S*[#$]|[A-Z][\w ]+ \(untrusted(?: metadata|, for context)\)"
    r"|\W*Add Copilot custom instructions).*$"
    r"|^.*(?::|\)) error [A-Z]+\d+:.*$|^\W*(?:\[REDACTED\w*\]\W*)+$", re.M)
# What stays of pasted output that shows a failure. Showing it is a statement about the agent's work.
FAILURE = "FAILURE"
_FAILING = re.compile(r"Traceback \(|\w*(?:Error|Exception)\b|\berror(?:\[\w+\]| \w+)?:|\bFAIL(?:ED|URE|URES)?\b"
                      r"|npm err!|\bexit(?:ed with)? code [1-9]|\bpanic(?:ked|:)|\bfatal:"
                      r"|\b[1-9]\d* (?:failed|failing|errors)\b")
_MARKS = re.compile(r"(?<![\w*~#])[*_~#]{1,6}(?=\S)|(?<=\S)[*_~]{1,3}(?![\w*~])")
_BULLETS = re.compile(r"^(?:(?:[#*•·–-]+|\d+[.)]|\[[ xX]\]) )+")

_ENGLISH = "the and to is in it that this for on with not be are should please can you we i have do of if from"
_OTHER = ("el los las una para por que está como pero não uma você com les des une pas dans avec sur und ist nicht der "
          "das ein eine mit che sono della non een het van niet voor je nie jest się że bir ve için bu değil yang dan "
          "untuk dengan không của và là att och det som ikke og")


def drop_memories(text: str) -> str:
    """Remove injected memory blocks. Runs before anything else looks at a prompt."""
    return MEMORIES.sub(" ", text)


def _pasted(found: re.Match[str]) -> str:
    return f"\n{FAILURE}\n" if _FAILING.search(found[0]) else "\n"


def own_words(text: str) -> str:
    """The author's own sentences, one line each. Code, links and failing output leave CODE, LINK and FAILURE behind."""
    text = _QUOTES.sub("", _BLOCKS.sub(" ", html.unescape(drop_memories(text))))
    if _SIGNED.search(text):
        return ""
    for pattern, replacement in ((_FENCES, _pasted), (_TAGS, " "), (_MARKDOWN_LINK, r"\1"), (_LINK, "LINK"),
                                 (_INLINE_CODE, "CODE"), (_MACHINE_LINES, _pasted), (AGENT, " "), (_MARKS, "")):
        text = pattern.sub(replacement, text)
    lines = (re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in text.replace("’", "'").split("\n"))
    lines = (_BULLETS.sub("", line).strip(" ,:-") for line in lines)
    return "\n".join(line for line, _ in groupby(line for line in lines if line))


def is_english(text: str) -> bool:
    """Latin letters, and no more function words of other languages than of English. Short commands have neither."""
    letters = [char for char in text if char.isalpha()]
    if not letters or sum(char.isascii() for char in letters) < 0.9 * len(letters):
        return False
    words = Counter(re.findall(r"[^\W\d_]+", text.lower()))
    return sum(words[w] for w in _ENGLISH.split()) >= sum(words[w] for w in _OTHER.split())


_MASKS = (
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"),
    (re.compile(r"(?:https?://|www\.|git@|(?:github|gitlab|bitbucket|huggingface)\.\w+[/:])[^\s<>\"')\]]+", re.I),
     "[link]"),
    (re.compile(r"\b[\w.-]+/[\w.-]+#\d+"), "[link]"),
    (re.compile(r"(?<![\w.`/])@(?!(?:copilot|claude|codex)\b)[A-Za-z0-9][\w-]*", re.I), "@user"),
    (re.compile(r"(/(?:home|Users)/)[^/\s\"']+"), r"\1user"),
    (re.compile(r"(\b[A-Za-z]:\\+Users\\+)[^\\\s\"']+"), r"\1user"),
)


def mask(text: str) -> str:
    """Hide names, addresses and credentials in text that a person or another program will read."""
    text = redact(html.unescape(drop_memories(text)))
    for pattern, replacement in _MASKS:
        text = pattern.sub(replacement, text)
    return text
