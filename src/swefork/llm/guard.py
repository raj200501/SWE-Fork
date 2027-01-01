"""Fail-closed free-tier guard. Every request passes through here before it can be sent.

Four independent layers keep spend at zero:
  1. the operator must confirm that the key's project has no billing (an environment flag);
  2. the model id must be on the exact-match free-tier allowlist;
  3. the request body may contain only plain text generation with function declarations,
     so no paid add-on (search grounding, context caches, priority tier) can be attached;
  4. a halt file, written by the tripwires, blocks every later request from any process.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from swefork.llm.errors import GuardViolation
from swefork.llm.models import ModelSpec, require_allowed
from swefork.util.clock import iso, utc_now
from swefork.util.jsonio import read_json, write_json

CONFIRM_VAR = "SWE_FORK_CONFIRM_FREE_TIER_PROJECT"
KEY_VAR = "GEMINI_API_KEY"

_BODY_KEYS = {"contents", "systemInstruction", "tools", "toolConfig", "generationConfig"}
_GENERATION_KEYS = {"maxOutputTokens", "thinkingConfig"}
MAX_OUTPUT_TOKENS = 16_384


class ApiKey:
    """Holds the key without ever showing it through repr, str, format or pickling."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "ApiKey([REDACTED])"

    __str__ = __repr__

    def __format__(self, spec: str) -> str:
        return repr(self)

    def __reduce__(self) -> Any:
        raise TypeError("ApiKey cannot be serialized")


class FreeTierGuard:
    def __init__(self, halt_file: Path) -> None:
        self.halt_file = halt_file

    def require_operator_confirmation(self) -> None:
        if os.environ.get(CONFIRM_VAR) != "1":
            raise GuardViolation(
                f"{CONFIRM_VAR}=1 is required. Set it only if the Google Cloud project behind "
                f"{KEY_VAR} has no billing account linked."
            )

    def require_not_halted(self) -> None:
        if self.halt_file.exists():
            reason = read_json(self.halt_file).get("reason", "unknown")
            raise GuardViolation(f"collection is halted: {reason} (see {self.halt_file})")

    def halt(self, reason: str) -> None:
        """Trip the global stop. Only a person should remove the file."""
        write_json(self.halt_file, {"reason": reason, "at": iso(utc_now())})

    def key(self) -> ApiKey:
        self.require_operator_confirmation()
        self.require_not_halted()
        value = os.environ.get(KEY_VAR, "").strip()
        if not value:
            raise GuardViolation(f"{KEY_VAR} is not set")
        return ApiKey(value)

    def check_request(self, model_id: str, body: dict[str, Any]) -> ModelSpec:
        self.require_operator_confirmation()
        self.require_not_halted()
        spec = require_allowed(model_id)
        extra = set(body) - _BODY_KEYS
        if extra:
            raise GuardViolation(f"request fields not allowed on the free tier path: {sorted(extra)}")
        for tool in body.get("tools", []):
            if set(tool) != {"functionDeclarations"}:
                raise GuardViolation(f"only function declarations are allowed as tools, got {sorted(tool)}")
        config = body.get("generationConfig", {})
        extra = set(config) - _GENERATION_KEYS
        if extra:
            raise GuardViolation(f"generationConfig fields not allowed: {sorted(extra)}")
        limit = config.get("maxOutputTokens")
        if not isinstance(limit, int) or not 0 < limit <= MAX_OUTPUT_TOKENS:
            raise GuardViolation(f"maxOutputTokens must be set, between 1 and {MAX_OUTPUT_TOKENS}")
        return spec
