"""What a model gets to see of its own past."""
from __future__ import annotations

import json

from swefork.agents import (
    GONE,
    NOT_BY_GEMINI,
    NUDGE,
    GeminiAgent,
    ScriptedAgent,
    Step,
    as_the_user_saw_it,
    made_to_fit,
    without_old_reasoning,
)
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


def submit(summary: str) -> dict:
    return {"functionCall": {"name": "submit_stage", "args": {"summary": summary}}}


def test_short_history_shows_messages_and_closing_words_and_the_latest_turn_in_full():
    latest = [user("three"), model(THOUGHT, CALL), result("read_file"), model({"text": "All done."}), user(NUDGE),
              model(CALL), result("read_file")]
    history = [user("one"), model(THOUGHT, CALL), result("read_file"), model({"text": "Ready."}, submit("Added it.")),
               result("submit_stage"), user("please fix this"), model(THOUGHT, {"text": "It is fixed."}),
               user("two"), model(CALL), result("read_file"), *latest]
    before = repr(history)
    assert as_the_user_saw_it(history) == [
        user("one"), model({"text": "Added it."}), user("please fix this"), model({"text": "It is fixed."}),
        user("two"),  # Cut off at the reply limit, so there are no closing words.
        *latest]
    assert repr(history) == before, "the stored conversation must not change"
    assert as_the_user_saw_it(latest) == latest, "a request to finish is not a new turn"


def test_short_history_keeps_a_message_that_follows_a_request_to_finish():
    """If the last allowed reply had no tool call, both are in one item. The message may state the rule."""
    both = {"role": "user", "parts": [{"text": NUDGE}, {"text": "two: the rule"}]}
    history = [user("one"), model({"text": "All done."}), both, model(CALL), result("read_file"), user("three")]
    assert as_the_user_saw_it(history) == [user("one"), model({"text": "All done."}), both, user("three")]


def test_short_history_keeps_what_the_user_answered():
    def ask(kind: str) -> dict:
        return {kind: {"name": "ask_user", kind.removeprefix("function").lower(): {}}}

    look = {"functionResponse": {"name": "read_file", "response": {}}}
    history = [user("one"), model(THOUGHT, CALL, ask("functionCall")),
               {"role": "user", "parts": [look, ask("functionResponse")]}, model(submit("Added it.")),
               result("submit_stage"), user("two")]
    assert as_the_user_saw_it(history) == [
        user("one"), model(ask("functionCall")), {"role": "user", "parts": [ask("functionResponse")]},
        model({"text": "Added it."}), user("two")]


def returned(name: str, text: str) -> dict:
    return {"role": "user", "parts": [{"functionResponse": {"name": name, "response": {"text": text}}}]}


def test_a_long_turn_loses_old_reasoning_first_and_then_the_oldest_results():
    def work(old_thought: list[dict], *seen: str) -> list[dict]:
        """Five replies with their results; only the latest one has to keep its reasoning."""
        names = ["read_file", "ask_user", "read_file", "run_bash", "read_file"]
        return [user("x" * 400), *(item for place, name in enumerate(names) for item in (
            model(*([THOUGHT] if place == 4 else old_thought), CALL), returned(name, seen[place])))]

    full, gone = "r" * 1000, GONE
    turn = work([THOUGHT], *[full] * 5)
    size = len(json.dumps(turn))
    assert made_to_fit(turn, size) == turn
    assert made_to_fit(turn, size - 1) == work([], *[full] * 5)
    assert made_to_fit(turn, size - 400) == work([], gone, full, full, full, full), "only as much as is needed"
    assert made_to_fit(turn, 10) == work([], gone, full, full, full, full), \
        "the user's answers and the results of the three latest replies always stay"
    longer = [*turn, model(THOUGHT, CALL), returned("run_bash", full)]
    results = [item["parts"][0]["functionResponse"]["response"]["text"] for item in made_to_fit(longer, 10)[2::2]]
    assert results == [gone, full, gone, full, full, full]
    assert turn == work([THOUGHT], *[full] * 5), "the stored conversation must not change"


def test_only_gemma_gets_the_short_history():
    sent = {}

    class Client:
        def generate(self, model, body, **_):
            sent[model] = body["contents"]

    history = [user("one"), model(THOUGHT, CALL), result("read_file"), model(submit("Added it.")),
               result("submit_stage"), user("two")]
    for name in ("gemma-4-31b-it", "gemini-3.1-flash-lite"):
        GeminiAgent(Client(), name, replies=20).reply(history, Step("t2", 0, 0), None, "key")
    assert sent == {"gemma-4-31b-it": [user("one"), model({"text": "Added it."}), user("two")],
                    "gemini-3.1-flash-lite": history}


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
