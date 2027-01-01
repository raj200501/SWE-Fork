"""Departments against the options of a choice question."""
from __future__ import annotations

from collections import Counter

from pollbook.anonymity import shown
from pollbook.session import Session


def cross_table(session: Session, question_id: str) -> dict[str, dict[str, int | str]]:
    """Number of people per department and option, and for the whole company in the last row."""
    survey = session.survey
    question = survey.question(question_id, "choice")
    rows = {name: Counter() for name in (*sorted({sheet.department for sheet in survey.sheets}), "All")}
    for department, answer in survey.answers_to(question_id):
        rows[department][answer] += 1
        rows["All"][answer] += 1
    return {name: {option: shown(row[option], row[option]) for option in question.options}
            for name, row in rows.items()}
