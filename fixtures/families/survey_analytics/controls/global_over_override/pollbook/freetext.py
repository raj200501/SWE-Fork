"""What people wrote in their own words."""
from __future__ import annotations

from collections import Counter

from pollbook.anonymity import shown
from pollbook.session import Session
from pollbook.wording import plain_form


def common_answers(session: Session, question_id: str, limit: int = 10) -> list[tuple[str, int | str]]:
    """Pairs of answer and number of people, most frequent first.

    Different spellings of an answer count together. The list shows the one that came in first.
    """
    session.survey.question(question_id, "text")
    people: Counter[str] = Counter()
    spelling: dict[str, str] = {}
    for _, text in session.survey.answers_to(question_id):
        form = plain_form(text)
        people[form] += 1
        spelling.setdefault(form, text)
    return [(spelling[form], shown(count, count, session.reader)) for form, count in people.most_common(limit)]
