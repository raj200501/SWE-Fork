"""Where the sheets come from."""
from __future__ import annotations

from collections import Counter

from pollbook.anonymity import shown
from pollbook.session import Session


def turnout(session: Session) -> dict[str, int | str]:
    """Number of sheets per department, in alphabetical order."""
    sheets = Counter(sheet.department for sheet in session.survey.sheets)
    return {department: shown(count, count, session.reader) for department, count in sorted(sheets.items())}
