"""Wrap the prose of the draft at 120 characters. Tables, captions, headings, formulas and comments stay as they are.

"Section 6.1" always stays on one line, because the check of the numbers reads line by line.
"""
import re
import sys
import textwrap
from pathlib import Path


def wrapped(text):
    out = []
    for block in re.split(r"\n{2,}", text.rstrip("\n")):
        first = block.lstrip()
        if re.match(r"(\||!\[|#|\*\*(Table|Figure) @|<!--|```|\$\$|[A-Z]+$)", first):
            out.append(block)
            continue
        items = re.split(r"\n(?=(?:- |\d+\. ))", block)
        done = []
        for item in items:
            mark = re.match(r"(- |\d+\. )", item)
            indent = " " * len(mark.group(1)) if mark else ""
            words = re.sub(r"\b(Sections?|Appendix|Appendices) (?=[A-Z\d])", "\\1\u00a0", " ".join(item.split()))
            done.append("\n".join(textwrap.wrap(words, 120, subsequent_indent=indent, break_long_words=False,
                                                 break_on_hyphens=False)).replace("\u00a0", " "))
        out.append("\n".join(done))
    return "\n\n".join(out) + "\n"


if __name__ == "__main__":
    for name in sys.argv[1:]:
        Path(name).write_text(wrapped(Path(name).read_text()))
