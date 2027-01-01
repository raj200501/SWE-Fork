"""Average answers to the questions with a scale."""
from __future__ import annotations

from collections import Counter

from pollbook.anonymity import shown
from pollbook.session import Session


def averages(session: Session, question_id: str | list[str]) -> dict[str, float | str]:
    """Average per department. With a list of questions, all answers to any of them count the same."""
    survey = session.survey
    wanted = [question_id] if isinstance(question_id, str) else question_id
    for name in wanted:
        survey.question(name, "scale")
    given: dict[str, list[int]] = {}
    people: Counter[str] = Counter()
    for sheet in survey.sheets:
        answers = [sheet.answers[name] for name in wanted if name in sheet.answers]
        if answers:
            given.setdefault(sheet.department, []).extend(answers)
            people[sheet.department] += 1  # One person, no matter how many of the questions they answered.
    return {department: shown(round(sum(answers) / len(answers), 2), people[department], session.reader)
            for department, answers in sorted(given.items())}
