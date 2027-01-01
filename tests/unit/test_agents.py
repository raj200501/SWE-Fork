"""What a model gets to see of its own past."""
from __future__ import annotations

from swefork.agents import NOT_BY_GEMINI, GeminiAgent, ScriptedAgent, Step, without_old_reasoning
from swefork.sandbox.tree import File, Tree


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
    gemma, gemini = (GeminiAgent(None, name, replies=20).describe()
                     for name in ("gemma-4-31b-it", "gemini-3.1-flash-lite"))
    assert gemma["history"] != gemini["history"]


def test_the_agent_is_told_its_reply_limit():
    assert "at most 20 replies" in GeminiAgent(None, "gemini-3.1-flash-lite", replies=20).describe()["system_prompt"]


def test_a_script_changes_only_what_differs_and_marks_its_calls_as_not_by_gemini():
    start = Tree({"a.py": File(b"1"), "b.py": File(b"1"), "c.py": File(b"1")})
    wanted = {"t1": Tree({"a.py": File(b"2"), "b.py": File(b"1")})}
    script = ScriptedAgent("x", start, wanted.get, before=("id",), after=("python3 -m unittest",), summary="Finished.")
    parts = script.reply([], Step("t1", 0, 0), None, "").content["parts"]
    assert [(p["functionCall"]["name"], next(iter(p["functionCall"]["args"].values()))) for p in parts] == [
        ("run_bash", "id"), ("write_file", "a.py"), ("run_bash", "rm -f -- 'c.py'"),
        ("run_bash", "python3 -m unittest"), ("submit_stage", "Finished.")]
    assert [p.get("thoughtSignature") for p in parts] == [NOT_BY_GEMINI, None, None, None, None]
    after_complaint = script.reply([], Step("t1", 1, 0), None, "").content["parts"]
    assert [p["functionCall"]["name"] for p in after_complaint] == ["submit_stage"]


def test_a_patient_script_looks_before_it_writes_and_submits_last():
    """Models that take over go on in this way. After a script that did all at once, some changed files unseen."""
    start = Tree({"a.py": File(b"1"), "b.py": File(b"1")})
    script = ScriptedAgent("x", start, {"t1": start.overlay({"a.py": File(b"2"), "new.py": File(b"3")})}.get,
                           after=("python3 -m unittest",), summary="The tests pass.", patient=True)
    replies = [[(c["name"], *c["args"].values()) for c in script.reply([], Step("t1", 0, i), None, "").function_calls]
               for i in range(3)]
    assert replies == [
        [("read_file", "a.py")],
        [("write_file", "a.py", "2"), ("write_file", "new.py", "3"), ("run_bash", "python3 -m unittest")],
        [("submit_stage", "Changed a.py, new.py. The tests pass.")]]
    after_complaint = script.reply([], Step("t1", 1, 0), None, "").function_calls
    assert [call["name"] for call in after_complaint] == ["submit_stage"]
