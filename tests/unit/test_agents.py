"""What a model gets to see of its own past."""
from __future__ import annotations

from swefork.agents import GeminiAgent, without_old_reasoning


def user(text: str) -> dict:
    return {"role": "user", "parts": [{"text": text}]}


def result(name: str) -> dict:
    return {"role": "user", "parts": [{"functionResponse": {"name": name, "response": {}}}]}


def model(*parts: dict) -> dict:
    return {"role": "model", "parts": list(parts)}


THOUGHT = {"text": "hm", "thought": True}
CALL = {"functionCall": {"name": "read_file", "args": {}}, "thoughtSignature": "sig"}


def test_reasoning_is_kept_within_a_tool_chain_and_dropped_once_the_user_speaks_again():
    history = [user("one"), model(THOUGHT, CALL), result("read_file"), model(THOUGHT, CALL), result("read_file")]
    assert without_old_reasoning(history) == history
    later = [*history, user("two"), model(THOUGHT, CALL), result("read_file")]
    seen = without_old_reasoning(later)
    assert [THOUGHT in item["parts"] for item in seen if item["role"] == "model"] == [False, False, True]
    assert seen[1] == model(CALL)
    assert later[1] == model(THOUGHT, CALL), "the stored conversation must not change"


def test_the_history_rule_is_part_of_the_run_key():
    gemma, gemini = (GeminiAgent(None, name).describe() for name in ("gemma-4-31b-it", "gemini-3.1-flash-lite"))
    assert gemma["history"] != gemini["history"]
