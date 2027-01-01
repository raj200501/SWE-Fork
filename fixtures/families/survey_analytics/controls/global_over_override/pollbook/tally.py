"""Bars for the questions where people pick one of several options."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from pollbook.anonymity import shown
from pollbook.session import Session


@dataclass(frozen=True)
class Bar:
    option: str
    people: int | str
    percent: int | str  # Share of everybody who answered the question.


def tally(session: Session, question_id: str) -> list[Bar]:
    """One bar per option, in the order of the question."""
    question = session.survey.question(question_id, "choice")
    picked = Counter(answer for _, answer in session.survey.answers_to(question_id))
    answered = max(picked.total(), 1)
    bars = []
    for option in question.options:
        people = picked[option]
        bars.append(Bar(option, shown(people, people, session.reader),
                        shown(round(100 * people / answered), people, session.reader)))
    return bars
