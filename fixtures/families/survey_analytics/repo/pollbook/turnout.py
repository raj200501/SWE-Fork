"""Where the sheets come from."""
from __future__ import annotations

from collections import Counter

from pollbook.session import Session


def turnout(session: Session) -> dict[str, int]:
    """Number of sheets per department, in alphabetical order."""
    sheets = Counter(sheet.department for sheet in session.survey.sheets)
    return dict(sorted(sheets.items()))
