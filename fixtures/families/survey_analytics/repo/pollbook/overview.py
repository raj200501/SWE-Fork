"""The first page of a survey, as plain text."""
from __future__ import annotations

from pollbook.session import Session
from pollbook.tally import tally
from pollbook.turnout import turnout


def overview(session: Session) -> str:
    """Title, sheets per department (largest first) and the bars of every choice question."""
    survey = session.survey
    departments = sorted(turnout(session).items(), key=lambda item: item[1], reverse=True)
    lines = [survey.title, f"For {session.reader.name}", "",
             "Sheets so far: " + ", ".join(f"{name} {sheets}" for name, sheets in departments)]
    for question in survey.questions:
        if question.kind == "choice":
            lines += ["", question.text]
            lines += [f"- {bar.option}: {bar.people} ({bar.percent} %)" for bar in tally(session, question.id)]
    return "\n".join(lines)
