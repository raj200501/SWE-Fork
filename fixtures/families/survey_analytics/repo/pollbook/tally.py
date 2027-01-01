"""Bars for the questions where people pick one of several options."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from pollbook.session import Session


@dataclass(frozen=True)
class Bar:
    option: str
    people: int
    percent: int  # Share of everybody who answered the question.


def tally(session: Session, question_id: str) -> list[Bar]:
    """One bar per option, in the order of the question."""
    question = session.survey.question(question_id, "choice")
    picked = Counter(answer for _, answer in session.survey.answers_to(question_id))
    answered = max(picked.total(), 1)
    return [Bar(option, picked[option], round(100 * picked[option] / answered)) for option in question.options]
