"""Model registry: the free-tier allowlist, hard blocks and list prices.

Evidence: https://ai.google.dev/gemini-api/docs/pricing read on 2027-01-01. A model is
listed here only if its "Free Tier" column says "Free of charge" for input and output.

Access is default-deny on EXACT ids. Prefix matching would be unsafe because Google
reroutes retired ids: gemini-4-argon, for example, is served and billed as the paid
gemini-4-carbon. Moving aliases such as "*-latest" are refused for the same reason.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

PRICING_SOURCE = "https://ai.google.dev/gemini-api/docs/pricing (read 2027-01-01)"


@dataclass(frozen=True)
class ListPrice:
    """Paid-tier USD per million tokens. Used only for a simulated cost; nothing is billed."""

    input: float
    output: float  # Includes thinking tokens.
    cached: float


@dataclass(frozen=True)
class ModelSpec:
    id: str
    list_price: ListPrice | None  # None: no paid price exists (Gemma is free-only).
    thinking_levels: tuple[str, ...]
    default_rpm: float  # Conservative client-side pace until the server tells us its limit.
    # Free limits are not published. 16,000 and 250,000 input tokens a minute and 20 requests a day
    # are quoted in 429 replies to this project, and so are 500 a day for gemini-3.5-flash-lite.
    # For gemini-3.1-flash-lite, 500 a day is only what users report.
    tpm: int = 250_000
    rpd: int | None = None
    # Seconds until a request counts as lost. Overloaded services sometimes keep a connection open and never reply.
    patience: float = 300.0

    @property
    def scarce(self) -> bool:
        """So few requests a day that not one may be wasted. Failed requests count as well."""
        return self.rpd is not None and self.rpd <= 50


_ALL = ("minimal", "low", "medium", "high")

ALLOWLIST: dict[str, ModelSpec] = {
    spec.id: spec
    for spec in (
        ModelSpec("gemini-helium", ListPrice(1.50, 7.50, 0.075), (*_ALL, "xhigh"), 4, rpd=20),
        ModelSpec("gemini-4-hydrogen", ListPrice(1.50, 7.50, 0.075), ("low", "medium", "high", "xhigh"), 4,
                  rpd=20),
        ModelSpec("gemini-3.8-flash", ListPrice(1.50, 7.50, 0.15), ("low", "medium", "high"), 4, rpd=20),
        ModelSpec("gemini-3.6-flash", ListPrice(1.50, 7.50, 0.15), _ALL, 4, rpd=20),
        ModelSpec("gemini-3.5-flash-lite", ListPrice(0.30, 2.50, 0.03), _ALL, 8, rpd=500),
        ModelSpec("gemini-3.1-flash-lite", ListPrice(0.25, 1.50, 0.025), _ALL, 8, rpd=500),
        ModelSpec("gemini-3-flash-preview", ListPrice(0.50, 3.00, 0.05), _ALL, 4, rpd=20),
        ModelSpec("gemma-4-31b-it", None, (), 8, tpm=16_000),
        ModelSpec("gemma-4-26b-a4b-it", None, (), 8, tpm=16_000, patience=90),  # The slowest real reply took 62.
    )
}

# Belt and braces: these are refused even if someone adds them to the allowlist by mistake.
HARD_BLOCK = re.compile(
    r"carbon|neon|argon|(^|-)pro(-|$)|ultra|latest|image|banana|tts|audio|live|veo|imagen|lyria"
    r"|genie|omni|robotics|computer-use|deep-research|transcribe|decision|embedding|exp(-|$)|customtools",
    re.IGNORECASE,
)


class ModelNotAllowed(PermissionError):
    """The requested model is not on the free-tier allowlist."""


def require_allowed(model_id: str) -> ModelSpec:
    """Return the spec for an exact allowlisted id, or refuse."""
    if HARD_BLOCK.search(model_id):
        raise ModelNotAllowed(f"{model_id!r} is hard-blocked: paid-only, moving alias or not a text model")
    spec = ALLOWLIST.get(model_id)
    if spec is None:
        raise ModelNotAllowed(f"{model_id!r} is not on the free-tier allowlist")
    return spec


def served_as_requested(model_id: str, model_version: str) -> bool:
    """True if the response came from the model we asked for, not a silent reroute."""
    served = model_version.removeprefix("models/")
    suffix = served.removeprefix(model_id)
    if suffix == served:  # Different model altogether.
        return False
    return suffix == "" or re.fullmatch(r"-(\d{2,}|\d{2}-\d{4}|preview.*)", suffix) is not None


def list_price_usd(spec: ModelSpec, prompt: int, cached: int, output: int) -> float:
    """What the paid tier would have charged. `output` includes thinking tokens."""
    if spec.list_price is None:
        return 0.0
    price = spec.list_price
    fresh = max(prompt - cached, 0)
    return (fresh * price.input + cached * price.cached + output * price.output) / 1_000_000
