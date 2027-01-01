# Joins the parts of the draft and numbers tables and figures in the order of their captions.
import re, sys
from pathlib import Path
here = Path(__file__).resolve().parent
order = ["01-intro", "02-related", "03-problem", "04-architecture", "05-tasks", "06-setup", "07a-controls", "07b-live", "08-cases", "09-scaling", "10-limits", "99-references", "appendix"]
text = "\n\n".join((here / f"{n}.md").read_text().strip() for n in order if (here / f"{n}.md").exists()) + "\n"
text = text.replace("FUNNEL\n", (here / "05a-funnel.md").read_text().split("\n", 2)[2].strip() + "\n") if "\nFUNNEL\n" in text else text
for name in ("ABSTRACT", "BLIND", "COLLECTED", "CAPABILITIES", "TURNS", "FORKS", "APPROVALS", "GRADERS", "FAILURES", "REASONING", "EFFORT", "SERVICE", "CONCLUSION"):
    part = here / f"r-{name.lower()}.md"
    if part.exists(): text = re.sub(rf"(?m)^{name}$", lambda _: part.read_text().strip(), text, count=1)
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
print(len(text.split()), "words;", sorted(set(re.findall(r"\{\{([^}]+)\}\}", text))))
