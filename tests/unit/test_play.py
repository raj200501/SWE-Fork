"""Agents of other people: loading them, storing their turns, and the example that talks to a local model."""
from __future__ import annotations

import importlib.util
import json
import threading
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from swefork import cli, play
from swefork.agents import SYSTEM_PROMPT, Step
from swefork.engine import TurnLimits
from swefork.families import load_families
from swefork.llm.gemini import AttemptBudget
from swefork.llm.guard import MAX_OUTPUT_TOKENS
from swefork.play import CannotPlay, load_agent
from swefork.tools import NAMES
from swefork.util.jsonio import read_json

ROOT = Path(__file__).parents[2]
FAMILY, = load_families(ROOT / "fixtures" / "families", ["helpdesk_portal"])
EXAMPLE = ROOT / "examples" / "chat_agent.py"


# Loading and storing


def test_an_agent_is_a_function_in_a_file(tmp_path):
    (tmp_path / "json.py").write_text(  # The name of the file must not hide a module of Python.
        "from dataclasses import dataclass\n@dataclass\nclass Mine:\n    replies: int\n"
        "def make(replies):\n    return Mine(replies)\n")
    assert load_agent(f"{tmp_path / 'json.py'}:make", 24).replies == 24
    assert json.loads("[1]") == [1]
    for wrong in ("nowhere.py:make", str(tmp_path / "json.py"), ""):
        with pytest.raises(CannotPlay, match=r"expected file\.py:function"):
            load_agent(wrong, 24)
    with pytest.raises(CannotPlay, match="has no function 'mane'"):
        load_agent(f"{tmp_path / 'json.py'}:mane", 24)


class FakeEngine:
    """Plays a turn without containers."""

    def __init__(self, family, agent, store, limits) -> None:
        self.agent, self.limits = agent, limits

    def run(self, node, parent, run_key) -> dict:
        self.agent.played.append((node, parent))
        return {"node": node, "state": f"end of {node}", "agent": self.agent.describe(), "limits": asdict(self.limits)}


class Mine:
    def __init__(self, model="a") -> None:
        self.model, self.played = model, []

    def describe(self) -> dict:
        return {"kind": "mine", "model": self.model, "tools": ("a", "tuple", "becomes", "a", "list")}


def test_every_turn_starts_from_the_stored_end_of_its_parent_and_is_played_once(tmp_path, monkeypatch):
    monkeypatch.setattr(play, "TurnEngine", FakeEngine)
    agent, limits = Mine(), TurnLimits()

    def go(**more) -> list[str]:
        return [row["node"] for row in play.play(agent, "mine", FAMILY, tmp_path, limits, **more)]
    with pytest.raises(CannotPlay, match="starts from the end of t1, which has not been played"):
        go(turns=["t2"])
    assert go(turns=["t1", "t2"]) == ["t1", "t2"]
    assert go(turns=["t1", "t2", "t3"]) == ["t3"]
    assert agent.played == [("t1", None), ("t2", "end of t1"), ("t3", "end of t2")]
    stored = read_json(tmp_path / "attempts" / "mine" / "helpdesk_portal.r1.t3.json")
    assert (stored["model"], stored["rep"], stored["parent_job"]) == ("mine", 1, "mine/helpdesk_portal.r1.t2")
    agent.model = "b"
    with pytest.raises(CannotPlay, match="other settings"):
        go()
    assert go(rep=2, turns=["t1"]) == ["t1"]


@pytest.mark.parametrize("name", ["../up", "a/b", ".hidden", ""])
def test_a_name_must_fit_into_one_folder(name, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "VAR", tmp_path)
    assert cli.main(["play", name, f"{EXAMPLE}:agent"]) == 2
    assert "cannot be a name" in capsys.readouterr().err and not any(tmp_path.iterdir())


# The example


def example():
    spec = importlib.util.spec_from_file_location("chat_agent", EXAMPLE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def server():
    """A chat API that gives prepared answers and remembers what it was asked."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            asked.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            status, body = answers.pop(0)
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "http://localhost:1/elsewhere")
            data = json.dumps(body).encode()
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args) -> None:
            pass
    asked: list[dict] = []
    answers: list[tuple[int, dict]] = []
    service = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=service.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{service.server_port}/v1", asked, answers
    service.shutdown()
    service.server_close()


def said(**message) -> tuple[int, dict]:
    return 200, {"model": "tiny-1", "choices": [{"message": message, "finish_reason": "stop"}],
                 "usage": {"prompt_tokens": 70, "completion_tokens": 9}}


def call(name: str, arguments: str) -> dict:
    return {"id": "x", "type": "function", "function": {"name": name, "arguments": arguments}}


CONVERSATION = [
    {"role": "user", "parts": [{"text": "Please add a page."}, {"text": "Files: a.py"}]},
    {"role": "model", "parts": [{"text": "I look."}, {"functionCall": {"name": "read_file", "args": {"path": "a.py"}}},
                                {"functionCall": {"name": "run_bash", "args": {"command": "ls"}}}]},
    {"role": "user", "parts": [{"functionResponse": {"name": "read_file", "response": {"content": "é"}}},
                               {"functionResponse": {"name": "run_bash", "response": {"exit_code": 0}}}]},
    {"role": "user", "parts": [{"text": "And now?"}]}]


def ask(url: str):
    agent = example().ChatAgent(url, "tiny", 24)
    return agent.reply(CONVERSATION, Step("t1", 0, 0), AttemptBudget(5, 1000), "key")


def test_the_example_sends_the_conversation_and_understands_the_answer(server):
    url, asked, answers = server
    answers.append(said(content="Next.", tool_calls=[
        call("submit_stage", '{"summary": "Done."}'), call("run_bash", "")]))
    reply = ask(url)
    assert reply.content == {"role": "model", "parts": [
        {"text": "Next."}, {"functionCall": {"name": "submit_stage", "args": {"summary": "Done."}}},
        {"functionCall": {"name": "run_bash", "args": {}}}]}
    assert (reply.model_version, reply.usage["prompt"], reply.usage["output"]) == ("tiny-1", 70, 9)
    system, first, looked, one, two, last = asked[0]["messages"]
    assert system == {"role": "system", "content": SYSTEM_PROMPT.format(replies=24)}
    assert first == {"role": "user", "content": "Please add a page.\n\nFiles: a.py"}
    assert [c["id"] for c in looked["tool_calls"]] == [one["tool_call_id"], two["tool_call_id"]]
    assert json.loads(looked["tool_calls"][0]["function"]["arguments"]) == {"path": "a.py"}
    assert one["role"] == two["role"] == "tool" and json.loads(one["content"]) == {"content": "é"}
    assert last == {"role": "user", "content": "And now?"}
    assert {tool["function"]["name"] for tool in asked[0]["tools"]} == NAMES
    assert asked[0]["max_tokens"] == MAX_OUTPUT_TOKENS


@pytest.mark.parametrize("arguments", ['{"summary": ', "[1]"])
def test_broken_arguments_are_an_empty_reply(server, arguments):
    url, _, answers = server
    answers.append(said(content=None, tool_calls=[call("submit_stage", arguments)]))
    reply = ask(url)
    assert reply.content["parts"] == [] and not reply.function_calls and not reply.text


def test_the_example_never_leaves_this_machine(server):
    url, asked, answers = server
    for other in ("https://api.example.com/v1", "http://localhost.example.com/v1", "http://10.0.0.1/v1"):
        with pytest.raises(SystemExit, match="not on this machine"):
            example().ChatAgent(other, "tiny", 24)
    answers.append((302, {}))
    with pytest.raises(SystemExit, match="302"):
        ask(url)
    assert len(asked) == 1


def test_the_example_says_in_one_line_what_is_wrong_with_the_server(server):
    url, _, answers = server
    answers.append((400, {"error": "the context is too small"}))
    with pytest.raises(SystemExit, match=r"/v1/chat/completions: HTTP Error 400: .*the context is too small"):
        ask(url)
    with pytest.raises(SystemExit, match=r"127\.0\.0\.1:1/v1/chat/completions: .*refused"):
        ask("http://127.0.0.1:1/v1")
