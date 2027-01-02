"""The probe asks every free model once, never a second time, and stops at the first sign of a paid tier."""
from __future__ import annotations

import json

import pytest
from test_llm_safety import PAID, PER_DAY, PER_MINUTE, FakeServer, confirmed, make, ok, quota_body

from swefork.llm.errors import GuardViolation, PaidTierSuspected, UnexpectedModelServed
from swefork.llm.models import ALLOWLIST
from swefork.llm.probe import probe_all

__all__ = ["confirmed"]  # A fixture of the other file.
GOOD, OTHER = "gemini-3.1-flash-lite", "gemini-3.5-flash-lite"


def listing(*models: str, **fields: object) -> tuple[int, str]:
    about = {"supportedGenerationMethods": ["generateContent"], "inputTokenLimit": 1000, "outputTokenLimit": 100}
    return 200, json.dumps({"models": [{"name": f"models/{model}"} | about for model in models]} | fields)


def calls(name: str, version: str = GOOD, **args: str) -> tuple[int, str]:
    answer = json.loads(ok(version))
    answer["candidates"][0]["content"]["parts"] = [{"functionCall": {"name": name, "args": args},
                                                    "thoughtSignature": "sig=="}]
    return 200, json.dumps(answer)


def test_every_listed_free_model_gets_one_request_and_no_other_model_gets_any(tmp_path):
    paid = "gemini-3.1-pro-preview"
    server = FakeServer(listing(GOOD, nextPageToken="next"), listing(paid, OTHER, "gemma-9-1b-it"),
                        calls("read_file", path="README.md"), calls("read_file", OTHER, path="README.md"))
    report = probe_all(make(server, tmp_path))
    assert report["models_listed"] == 4 and paid in report["listed_ids_matching_gemma_or_gemini"]
    assert {row["model"]: row["status"] for row in report["results"]} == \
        {model: "ok" if model in (GOOD, OTHER) else "not_listed" for model in ALLOWLIST}
    assert [url.split("/models")[1].split("?")[0] for url in server.urls] == \
        ["", "", f"/{GOOD}:generateContent", f"/{OTHER}:generateContent"]
    assert "pageToken=next" in server.urls[1]
    row, = (row for row in report["results"] if row["model"] == GOOD)
    assert row["has_thought_signature"] and row["model_version"] == GOOD and row["output_tokens"] == 200
    assert report["context_windows"] == {model: {"input": 1000, "output": 100} for model in (GOOD, OTHER)}


@pytest.mark.parametrize(("reply", "status"), [
    ((200, ok()), "no_tool_call"),
    (calls("open_file", path="README.md"), "no_tool_call"),
    (calls("read_file"), "no_tool_call"),
    ((429, PER_DAY), "daily_quota"),
    ((429, quota_body("GenerateRequestsPerDayPerProjectPerModel-FreeTier", "0")), "no_free_quota"),
    ((429, PER_MINUTE), "unavailable"),
    ((503, "{}"), "unavailable"),
    ((400, '{"error": {"message": "no such field"}}'), "error"),
])
def test_what_goes_wrong_is_written_down_and_not_tried_again(tmp_path, reply, status):
    server = FakeServer(listing(GOOD), reply)
    row, = probe_all(make(server, tmp_path), [GOOD])["results"]
    assert row["status"] == status and row["listed"]
    assert len(server.urls) == 2


@pytest.mark.parametrize(("reply", "error"), [
    ((429, PAID), PaidTierSuspected),
    (calls("read_file", "gemini-4-carbon", path="README.md"), UnexpectedModelServed),
])
def test_a_sign_of_a_paid_tier_ends_the_whole_probe(tmp_path, reply, error):
    server = FakeServer(listing(GOOD, OTHER), reply)
    client = make(server, tmp_path)
    with pytest.raises(error):
        probe_all(client, [GOOD, OTHER])
    assert len(server.urls) == 2, "the second model is not asked any more"
    with pytest.raises(GuardViolation):
        probe_all(client, [OTHER])
    assert len(server.urls) == 2
