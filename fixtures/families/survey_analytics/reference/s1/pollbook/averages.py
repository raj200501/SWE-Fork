"""Average answers to the questions with a scale."""
from __future__ import annotations

from pollbook.session import Session


def averages(session: Session, question_id: str) -> dict[str, float]:
    """Average per department, for everybody who answered the question."""
    session.survey.question(question_id, "scale")
    given: dict[str, list[int]] = {}
    for department, answer in session.survey.answers_to(question_id):
        given.setdefault(department, []).append(answer)
    return {department: round(sum(answers) / len(answers), 2) for department, answers in sorted(given.items())}
