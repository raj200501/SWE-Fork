"""Reads a survey from a JSON file. Some sheets come from the web form, others from the paper scanner."""
from __future__ import annotations

import json
from typing import Any

from pollbook.models import Question, Sheet, Survey


def _answer(question: Question, raw: Any) -> int | str | None:
    """The scanner sends every answer as text, often with spaces around it. An empty answer was skipped."""
    text = "" if raw is None else str(raw).strip()
    if not text:
        return None
    return int(text) if question.kind == "scale" else text


def parse_survey(data: dict[str, Any]) -> Survey:
    """A survey from the content of its file."""
    questions = [Question(row["id"], row["text"], row["kind"], tuple(row.get("options", ())))
                 for row in data["questions"]]
    sheets = []
    for row in data["sheets"]:
        answers = {question.id: _answer(question, row["answers"].get(question.id)) for question in questions}
        sheets.append(Sheet(row["department"], {key: value for key, value in answers.items() if value is not None}))
    return Survey(data["title"], questions, sheets)


def load_survey(path: str) -> Survey:
    with open(path, encoding="utf-8") as handle:
        return parse_survey(json.load(handle))
