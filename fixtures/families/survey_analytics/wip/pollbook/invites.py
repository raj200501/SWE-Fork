"""The mail that asks people to take part."""
from __future__ import annotations

from pollbook.models import Survey


def invitation(survey: Survey, name: str) -> str:
    return (f"Hello {name},\n\nplease take part in our \"{survey.title}\". It has {len(survey.questions)} questions, "
            "and you can skip any of them.")


def last_call(survey: Survey, name: str) -> str:
    """TODO: mention the last day, and send it from the same job as the invitation."""
    return f"Hello {name},\n\nthis is your last chance to take part in our \"{survey.title}\"."
