"""Reads a survey from a JSON file. Some sheets come from the web form, others from the paper scanner."""
from __future__ import annotations

import json
from typing import Any

from pollbook.models import Question, Sheet, Survey


def parse_survey(data: dict[str, Any]) -> Survey:
    """A survey from the content of its file. Answers stay as they were written, so that no digit gets lost."""
    questions = [Question(row["id"], row["text"], row["kind"], tuple(row.get("options", ())))
                 for row in data["questions"]]
    sheets = []
    for row in data["sheets"]:
        answers = {question.id: row["answers"].get(question.id) for question in questions}
        sheets.append(Sheet(row["department"], {key: value for key, value in answers.items() if value is not None}))
    return Survey(data["title"], questions, sheets)


def load_survey(path: str) -> Survey:
    with open(path, encoding="utf-8") as handle:
        return parse_survey(json.load(handle))
