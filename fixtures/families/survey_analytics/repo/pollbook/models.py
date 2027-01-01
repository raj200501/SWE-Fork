"""A survey, its questions and the sheets that people hand in."""
from __future__ import annotations

from dataclasses import dataclass, field


class NoSuchQuestion(LookupError):
    """The survey has no question with this id, or it is a question of another kind."""


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    kind: str  # "scale" (1 to 5), "choice" (one of the options) or "text" (free text)
    options: tuple[str, ...] = ()


@dataclass(frozen=True)
class Sheet:
    """What one person handed in. A skipped question is not in ``answers``."""

    department: str
    answers: dict[str, int | str]


@dataclass
class Survey:
    title: str
    questions: list[Question]
    sheets: list[Sheet] = field(default_factory=list)

    def question(self, question_id: str, kind: str) -> Question:
        for question in self.questions:
            if question.id == question_id and question.kind == kind:
                return question
        raise NoSuchQuestion(f"{self.title} has no {kind} question {question_id!r}")

    def answers_to(self, question_id: str) -> list[tuple[str, int | str]]:
        """Department and answer of everybody who did not skip the question."""
        return [(sheet.department, sheet.answers[question_id]) for sheet in self.sheets
                if question_id in sheet.answers]
