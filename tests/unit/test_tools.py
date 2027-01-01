"""Whatever a model sends as a tool call, it gets an answer and the episode goes on."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from swefork.tools import call_tool


class Box:
    """Records what would be done in the container."""

    def __init__(self, **output) -> None:
        self.calls: list = []
        self.output = SimpleNamespace(**{"exit_code": 0, "stdout": b"", "stderr": b"", "timed_out": False,
                                         "overflowed": False} | output)

    def bash(self, command, seconds):
        self.calls.append((command, seconds))
        return self.output

    def file(self, **request):
        self.calls.append(request)
        return {"ok": True}


def call(name, box=None, **args):
    return call_tool(box or Box(), name, args, lambda question: f"re: {question}")


@pytest.mark.parametrize(("name", "args", "error"), [
    ("delete_everything", {}, "There is no tool named"),
    ("read_file", {}, "Missing argument: path"),
    ("edit_file", {"path": "a"}, "Missing argument: old_text, new_text"),
    ("run_bash", {"command": "ls", "timeout_seconds": "soon"}, "Invalid argument"),
    ("run_bash", {"command": "ls", "timeout_seconds": [1]}, "Invalid argument")])
def test_bad_calls_are_answered_with_an_error(name, args, error):
    box = Box()
    assert error in call(name, box, **args)["error"] and not box.calls


def test_paths_may_be_given_with_the_workspace_in_front():
    box = Box()
    for path in ("pkg/a.py", "/workspace/pkg/a.py"):
        call("read_file", box, path=path)
    assert [request["path"] for request in box.calls] == ["pkg/a.py"] * 2


def test_shell_results_say_when_a_command_was_stopped():
    assert call("run_bash", Box(stdout=b"ok\n"), command="ls") == {"exit_code": 0, "stdout": "ok\n"}
    assert "too long" in call("run_bash", Box(timed_out=True), command="sleep 999")["error"]
    assert "too much" in call("run_bash", Box(overflowed=True), command="yes")["error"]
    assert call("run_bash", Box(stderr=b"\xff"), command="x")["stderr"] == "\ufffd"


def test_questions_and_submission():
    assert call("ask_user", question="Why?") == {"answer": "re: Why?"}
    assert call("submit_stage", summary="Done.") == {"status": "submitted"}
