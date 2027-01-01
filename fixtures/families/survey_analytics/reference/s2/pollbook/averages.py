"""Average answers to the questions with a scale."""
from __future__ import annotations

from pollbook.anonymity import shown
from pollbook.session import Session


def averages(session: Session, question_id: str) -> dict[str, float | str]:
    """Average per department, for everybody who answered the question."""
    session.survey.question(question_id, "scale")
    given: dict[str, list[int]] = {}
    for department, answer in session.survey.answers_to(question_id):
        given.setdefault(department, []).append(answer)
    return {department: shown(round(sum(answers) / len(answers), 2), len(answers))
            for department, answers in sorted(given.items())}
