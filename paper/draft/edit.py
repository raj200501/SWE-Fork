"""Replace passages of the draft; line breaks in the source do not matter. Usage: from edit import change"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

def change(name, *pairs):
    path = HERE / name
    text = path.read_text()
    for old, new in pairs:
        pattern = r"\s+".join(re.escape(word) for word in old.split())
        found = re.findall(pattern, text)
        assert len(found) == 1, (name, len(found), old[:90])
        text = re.sub(pattern, lambda _: new, text)
    path.write_text(text)
