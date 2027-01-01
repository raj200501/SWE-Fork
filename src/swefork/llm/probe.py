"""Find out which free-tier models answer on this key: one small tool-calling request each.

The probe asks the model to call a tool, because a model that answers in text but cannot
call tools is useless for an agent benchmark. No request is ever retried here.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from swefork.llm.errors import (
    DailyQuotaExhausted,
    GeminiError,
    GuardViolation,
    NoFreeQuota,
    PaidTierSuspected,
    ServiceUnavailable,
    UnexpectedModelServed,
)
from swefork.llm.gemini import AttemptBudget, GeminiClient, allowed_and_listed
from swefork.llm.models import ALLOWLIST
from swefork.util.redact import redact

PROBE_BODY: dict[str, Any] = {
    "systemInstruction": {"parts": [{"text": "You can only act by calling the provided function."}]},
    "contents": [{"role": "user", "parts": [{"text": "Read the file README.md."}]}],
    "tools": [{"functionDeclarations": [{
        "name": "read_file",
        "description": "Read one text file from the repository.",
        "parameters": {"type": "OBJECT", "required": ["path"],
                       "properties": {"path": {"type": "STRING", "description": "Relative path"}}},
    }]}],
    "generationConfig": {"maxOutputTokens": 1024},
}


@dataclass(frozen=True)
class ProbeResult:
    model: str
    listed: bool
    status: str  # ok | no_tool_call | not_listed | daily_quota | no_free_quota | unavailable | error
    model_version: str | None = None
    latency_ms: int | None = None
    prompt_tokens: int | None = None
    output_tokens: int | None = None
    thought_tokens: int | None = None
    has_thought_signature: bool | None = None
    detail: str | None = None


def probe_one(client: GeminiClient, model: str) -> ProbeResult:
    try:
        reply = client.generate(model, PROBE_BODY, purpose="probe", budget=AttemptBudget(1, 20_000),
                                max_transient_retries=0)
    except (GuardViolation, PaidTierSuspected, UnexpectedModelServed):
        raise  # Safety stops must end the whole probe, not just this model.
    except DailyQuotaExhausted as error:
        return ProbeResult(model, True, "daily_quota", detail=f"limit {error.verdict.limit}")
    except NoFreeQuota as error:
        return ProbeResult(model, True, "no_free_quota", detail=str(error))
    except ServiceUnavailable as error:
        return ProbeResult(model, True, "unavailable", detail=str(error))
    except GeminiError as error:
        return ProbeResult(model, True, "error", detail=redact(str(error))[:300])
    calls = reply.function_calls
    called = bool(calls) and calls[0].get("name") == "read_file" and "path" in calls[0].get("args", {})
    return ProbeResult(
        model, True, "ok" if called else "no_tool_call", reply.model_version, reply.latency_ms,
        reply.usage["prompt"], reply.usage["output"], reply.usage["thoughts"],
        any("thoughtSignature" in part for part in reply.content["parts"]),
        None if called else f"finish {reply.finish_reason}: {reply.text[:120]!r}")


def probe_all(client: GeminiClient, models: list[str] | None = None) -> dict[str, Any]:
    """List models once, then probe each allowlisted model that the key can see."""
    listed = client.list_models()
    usable = allowed_and_listed(listed)
    limits = {str(m.get("name", "")).removeprefix("models/"): m for m in listed}
    results = []
    for model in models or sorted(ALLOWLIST):
        if model in usable:
            results.append(probe_one(client, model))
        else:
            results.append(ProbeResult(model, False, "not_listed"))
    return {
        "models_listed": len(listed),
        "listed_ids_matching_gemma_or_gemini": sorted(i for i in limits if i.startswith(("gemini", "gemma"))),
        "context_windows": {m: {"input": limits[m].get("inputTokenLimit"),
                                "output": limits[m].get("outputTokenLimit")} for m in usable},
        "results": [asdict(r) for r in results],
    }
