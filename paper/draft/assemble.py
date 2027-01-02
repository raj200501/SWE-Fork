# Joins the parts of the draft and numbers tables and figures in the order of their captions.
# python3 -B assemble.py report.md [root of the repository]: with the results in that folder, outcome.py chooses the
# sentences that follow from them, and readme.md takes the place of the section "Status" in README.md.
import re, sys
from pathlib import Path
from fill import wrapped
from outcome import choose
here = Path(__file__).resolve().parent
order = ["01-intro", "02-related", "03-problem", "04-architecture", "05-tasks", "06-setup", "07a-controls", "07b-live", "08-cases", "09-scaling", "10-limits", "99-references", "appendix", "appendix-e", "appendix-f", "appendix-g"]
def read(name):
    text = (here / f"{name}.md").read_text()
    return wrapped(choose(text, sys.argv[2])) if len(sys.argv) > 2 and name.startswith("r-") else text
text = "\n\n".join(read(n).strip() for n in order if (here / f"{n}.md").exists()) + "\n"
text = text.replace("FUNNEL\n", read("05a-funnel").split("\n", 2)[2].strip() + "\n") if "\nFUNNEL\n" in text else text
for name in ("ABSTRACT", "BLIND", "COLLECTED", "CAPABILITIES", "TURNS", "FORKS", "APPROVALS", "GRADERS", "FAILURES", "REASONING", "EFFORT", "SERVICE", "CONCLUSION"):
    part = f"r-{name.lower()}"
    if (here / f"{part}.md").exists(): text = re.sub(rf"(?m)^{name}$", lambda _: read(part).strip(), text, count=1)
numbers = {}
for kind in ("Table", "Figure"):
    for i, name in enumerate(re.findall(rf"^\*\*{kind} @([\w-]+)@\.\*\*", text, re.M), 1): numbers[kind, name] = i
def number(m):
    kind, name = m[1], m[3]
    if (kind, name) not in numbers: print("no such", kind, name, file=sys.stderr); return m[0]
    return f"{kind} {numbers[kind, name]}"  # On one line, also if the source has a line break there.
text = re.sub(r"\b(Table|Figure)(\s+)@([\w-]+)@", number, text)
left = sorted(set(re.findall(r"@[\w-]+@", text)))
if left: print("left over:", left, file=sys.stderr)
Path(sys.argv[1]).write_text(text)
if len(sys.argv) > 2 and (page := Path(sys.argv[2]) / "README.md").exists():  # The front page gets results, too.
    front = page.read_text(); new = wrapped(choose((here / "readme.md").read_text(), sys.argv[2])).strip() + "\n\n"
    page.write_text(re.sub(r"(?ms)^## (?:Status|Results)\n.*?(?=^## )", lambda _: new, front, count=1))
print(len(text.split()), "words;", len(re.findall(r"\[\[", text)), "open places;", sorted(set(re.findall(r"\{\{([^}]+)\}\}", text))))
