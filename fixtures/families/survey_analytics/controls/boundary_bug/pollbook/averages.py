"""Average answers to the questions with a scale."""
from __future__ import annotations

from collections import Counter

from pollbook.anonymity import shown
from pollbook.session import Session


def averages(session: Session, question_id: str | list[str]) -> dict[str, float | str]:
    """Average per department, over one question or several."""
    survey = session.survey
    wanted = [question_id] if isinstance(question_id, str) else question_id
    people = Counter(sheet.department for sheet in survey.sheets if any(name in sheet.answers for name in wanted))
    per_question: dict[str, list[float]] = {}
    for name in wanted:
        survey.question(name, "scale")
        given: dict[str, list[int]] = {}
        for department, answer in survey.answers_to(name):
            given.setdefault(department, []).append(answer)
        for department, answers in given.items():
            per_question.setdefault(department, []).append(sum(answers) / len(answers))
    return {department: shown(round(sum(values) / len(values), 2), people[department])
            for department, values in sorted(per_question.items())}
