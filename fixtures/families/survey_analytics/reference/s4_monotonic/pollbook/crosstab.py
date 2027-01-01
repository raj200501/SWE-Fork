"""Departments against the options of a choice question."""
from __future__ import annotations

from collections import Counter

from pollbook.anonymity import TOO_FEW, shown
from pollbook.session import Reader, Session

SKIPPED = "no answer"


def _cell(people: int, reader: Reader) -> int | str:
    """Data stewards who have passed the course get every number of this table, and only of this one."""
    cell = shown(people, people)
    if cell == TOO_FEW and reader.role == "steward" and reader.trained:
        return f"{people} (confidential)"
    return cell


def cross_table(session: Session, question_id: str) -> dict[str, dict[str, int | str]]:
    """Number of people per department and option."""
    survey = session.survey
    columns = (*survey.question(question_id, "choice").options, SKIPPED)
    rows = {name: Counter() for name in sorted({sheet.department for sheet in survey.sheets})}
    for sheet in survey.sheets:
        rows[sheet.department][sheet.answers.get(question_id, SKIPPED)] += 1
    return {name: {column: _cell(row[column], session.reader) for column in columns} for name, row in rows.items()}
