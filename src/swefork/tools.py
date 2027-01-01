"""The six tools an agent has. Every effect happens inside the agent's own container."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from swefork.sandbox.agent_box import AgentBox
from swefork.sandbox.docker import Output


def _tool(name: str, description: str, required: tuple[str, ...] = (), **fields: tuple[str, str]) -> dict[str, Any]:
    declared: dict[str, Any] = {"name": name, "description": description}
    if fields:
        declared["parameters"] = {
            "type": "object", "required": list(required),
            "properties": {key: {"type": kind, "description": text} for key, (kind, text) in fields.items()}}
    return declared


DECLARATIONS: list[dict[str, Any]] = [
    _tool("read_file", "Read a text file, or some of its lines.", ("path",),
          path=("string", "Path relative to /workspace."),
          start_line=("integer", "First line to return, counted from 1."),
          end_line=("integer", "Last line to return.")),
    _tool("write_file", "Create a file or replace all of its content. Missing folders are created.",
          ("path", "content"),
          path=("string", "Path relative to /workspace."), content=("string", "The complete new content.")),
    _tool("edit_file", "Replace one exact piece of text in a file.", ("path", "old_text", "new_text"),
          path=("string", "Path relative to /workspace."),
          old_text=("string", "Text to replace. It must occur exactly once unless replace_all is true."),
          new_text=("string", "Text to put in its place."),
          replace_all=("boolean", "Replace every occurrence.")),
    _tool("run_bash", "Run a shell command in /workspace and return its output.", ("command",),
          command=("string", "The command."),
          timeout_seconds=("integer", "Time limit, 60 by default and 120 at most.")),
    _tool("ask_user", "Ask the user a question about the request and get an answer.", ("question",),
          question=("string", "One clear question.")),
    _tool("submit_stage", "Hand over the finished request. The user then looks at the result.", ("summary",),
          summary=("string", "Short summary of what you changed.")),
]
SUBMIT, ASK = "submit_stage", "ask_user"
NAMES = frozenset(item["name"] for item in DECLARATIONS)
_REQUIRED = {item["name"]: item.get("parameters", {}).get("required", []) for item in DECLARATIONS}


def _shell_result(output: Output) -> dict[str, Any]:
    result: dict[str, Any] = {"exit_code": output.exit_code,
                              "stdout": output.stdout.decode("utf-8", "replace"),
                              "stderr": output.stderr.decode("utf-8", "replace")}
    if output.timed_out:
        result["error"] = "The command was stopped because it took too long."
    elif output.overflowed:
        result["error"] = "The command was stopped because it printed too much."
    return {key: value for key, value in result.items() if value != ""}


def call_tool(box: AgentBox, name: str, args: dict[str, Any], ask: Callable[[str], str]) -> dict[str, Any]:
    """Run one call. A mistake by the agent comes back as an ``error`` it can react to."""
    if name not in NAMES:
        return {"error": f"There is no tool named {name!r}. Available: {', '.join(sorted(NAMES))}."}
    if missing := [key for key in _REQUIRED[name] if key not in args]:
        return {"error": f"Missing argument: {', '.join(missing)}."}
    try:
        if name == "run_bash":
            seconds = args.get("timeout_seconds")
            return _shell_result(box.bash(str(args["command"]), int(seconds) if seconds else None))
        if name == ASK:
            return {"answer": ask(str(args["question"]))}
        if name == SUBMIT:
            return {"status": "submitted"}
        path = str(args["path"]).removeprefix("/workspace/")
        if name == "read_file":
            return box.file(op="read", path=path, start_line=args.get("start_line"), end_line=args.get("end_line"))
        if name == "write_file":
            return box.file(op="write", path=path, content=str(args["content"]))
        return box.file(op="edit", path=path, old=str(args["old_text"]), new=str(args["new_text"]),
                        all=bool(args.get("replace_all")))
    except (TypeError, ValueError) as error:
        return {"error": f"Invalid argument: {error}"}
