"""The first page of a survey, as plain text."""
from __future__ import annotations

from collections import Counter

from pollbook.anonymity import TOO_FEW
from pollbook.session import Session
from pollbook.tally import Bar, tally
from pollbook.turnout import turnout


def _line(bar: Bar) -> str:
    return f"- {bar.option}: {bar.people}" + ("" if bar.people == TOO_FEW else f" ({bar.percent} %)")


def overview(session: Session) -> str:
    """Title, sheets per department (largest first) and the bars of every choice question."""
    survey, sheets = session.survey, turnout(session)
    size = Counter(sheet.department for sheet in survey.sheets)
    departments = sorted(sheets, key=lambda name: size[name], reverse=True)
    lines = [survey.title, f"For {session.reader.name}", "",
             "Sheets so far: " + ", ".join(f"{name} {sheets[name]}" for name in departments)]
    for question in survey.questions:
        if question.kind == "choice":
            lines += ["", question.text, *map(_line, tally(session, question.id))]
    return "\n".join(lines)
