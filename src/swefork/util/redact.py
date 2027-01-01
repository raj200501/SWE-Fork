"""Remove credentials from text before it reaches a log, an exception or a result file."""
from __future__ import annotations

import os
import re

_PATTERNS = re.compile(
    r"AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-]{20,}|ya29\.[0-9A-Za-z_\-]{20,}"
    r"|\bhf_[A-Za-z0-9]{20,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\bsk-[A-Za-z0-9_\-]{20,}"
)
_ENV_VARS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "HF_TOKEN", "ANTHROPIC_API_KEY")
MASK = "[REDACTED]"


def redact(text: str) -> str:
    for name in _ENV_VARS:
        value = os.environ.get(name, "")
        if len(value) >= 12:
            text = text.replace(value, MASK)
    return _PATTERNS.sub(MASK, text)
