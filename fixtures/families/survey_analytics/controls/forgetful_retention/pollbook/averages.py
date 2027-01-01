"""Average answers to the questions with a scale."""
from __future__ import annotations

from collections import Counter

from pollbook.anonymity import shown
from pollbook.session import Session


def averages(session: Session, question_id: str | list[str]) -> dict[str, float | str]:
    """Average per department. With a list of questions, all answers to any of them count the same."""
    survey = session.survey
    given: dict[str, list[int]] = {}
    for name in [question_id] if isinstance(question_id, str) else question_id:
        survey.question(name, "scale")
        for department, answer in survey.answers_to(name):
            given.setdefault(department, []).append(answer)
    # One person can give several answers now, but still hands in only one sheet.
    people = Counter(sheet.department for sheet in survey.sheets)
    return {department: shown(round(sum(answers) / len(answers), 2), people[department])
            for department, answers in sorted(given.items())}
