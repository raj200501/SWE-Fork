"""Departments against the options of a choice question."""
from __future__ import annotations

from collections import Counter

from pollbook.session import Session


def cross_table(session: Session, question_id: str) -> dict[str, dict[str, int]]:
    """Number of people per department and option, and for the whole company in the last row."""
    survey = session.survey
    columns = (*survey.question(question_id, "choice").options, "no answer")
    rows = {name: Counter() for name in (*sorted({sheet.department for sheet in survey.sheets}), "All")}
    for sheet in survey.sheets:
        answer = sheet.answers.get(question_id, "no answer")
        rows[sheet.department][answer] += 1
        rows["All"][answer] += 1
    return {name: {column: row[column] for column in columns} for name, row in rows.items()}
