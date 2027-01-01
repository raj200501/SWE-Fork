"""Agents: a live Gemini model, or a script that plays a known behavior.

Both answer a conversation with one model turn in the same wire format, so scripted
controls run through exactly the same tools, user and grading as live models.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from swefork.llm.gemini import AttemptBudget, GeminiClient, Reply
from swefork.llm.guard import MAX_OUTPUT_TOKENS
from swefork.sandbox.tree import File, Tree
from swefork.tools import DECLARATIONS
from swefork.trajectory import NODES

SYSTEM_PROMPT = """\
You are a software engineer working on a Python project in /workspace. The user sends one request at a time. \
Use the tools to look at the project, change it and run commands. There is no network access, and only the Python \
standard library is installed. When you have finished a request, call submit_stage with a short summary. The user \
then looks at the result and may send another request.

You can call several tools in one reply. Do that whenever the calls do not depend on each other, for example to read \
several files at once."""


@dataclass(frozen=True)
class Step:
    """Where in the episode a reply is needed."""

    node: str
    correction: int  # 0 for the original message of the turn, 1 after the first complaint, ...
    index: int       # How many replies this phase has had already.


class Agent(Protocol):
    def describe(self) -> dict[str, Any]:
        """Settings that could change results. They become part of the run key."""

    def reply(self, contents: list[dict[str, Any]], step: Step, budget: AttemptBudget, run_key: str) -> Reply:
        """The next model turn for this conversation."""


def without_old_reasoning(contents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop the reasoning that came before the latest user message.

    Gemma's model card: "Thoughts from previous model turns must not be added before the next
    user turn begins", except within a chain of tool calls.
    """
    latest = max((i for i, item in enumerate(contents)
                  if item["role"] == "user" and any("text" in part for part in item["parts"])), default=0)
    return [item if i > latest or item["role"] == "user" else
            {**item, "parts": [part for part in item["parts"] if not part.get("thought")]}
            for i, item in enumerate(contents)]


class GeminiAgent:
    def __init__(self, client: GeminiClient, model: str, thinking: str | None = None, *,
                 purpose: str = "live") -> None:
        self.client, self.model, self.thinking, self.purpose = client, model, thinking, purpose
        self.drops_reasoning = model.startswith("gemma")

    def describe(self) -> dict[str, Any]:
        return {"kind": "gemini", "model": self.model, "thinking": self.thinking or "model default",
                "system_prompt": SYSTEM_PROMPT, "tools": DECLARATIONS, "max_output_tokens": MAX_OUTPUT_TOKENS,
                "history": "without reasoning of earlier turns" if self.drops_reasoning else "complete"}

    def reply(self, contents: list[dict[str, Any]], step: Step, budget: AttemptBudget, run_key: str) -> Reply:
        config: dict[str, Any] = {"maxOutputTokens": MAX_OUTPUT_TOKENS}
        if self.thinking:
            config["thinkingConfig"] = {"thinkingLevel": self.thinking}
        if self.drops_reasoning:
            contents = without_old_reasoning(contents)
        body = {"systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]}, "contents": contents,
                "tools": [{"functionDeclarations": DECLARATIONS}], "generationConfig": config}
        return self.client.generate(self.model, body, purpose=self.purpose, budget=budget, run_key=run_key)


Plan = Callable[[str], Tree | None]  # Turn id to the workspace that the script wants to have then.


class ScriptedAgent:
    """Writes prepared files with the normal tools, then submits. Costs nothing."""

    def __init__(self, name: str, start: Tree, plan: Plan, commands: tuple[str, ...] = ()) -> None:
        self.name, self._start, self._plan, self._commands = name, start, plan, commands

    def describe(self) -> dict[str, Any]:
        return {"kind": "scripted", "model": self.name}

    def _wanted(self, node: str | None) -> Tree:
        """The script's workspace after ``node``; unchanged turns inherit from their parent."""
        if node is None:
            return self._start
        return self._plan(node) or self._wanted(NODES[node].parent)

    def reply(self, contents: list[dict[str, Any]], step: Step, budget: AttemptBudget, run_key: str) -> Reply:
        calls: list[tuple[str, dict[str, Any]]] = []
        if step.correction == 0:
            calls += [("run_bash", {"command": command}) for command in self._commands]
            before, after = self._wanted(NODES[step.node].parent), self._wanted(step.node)
            for path, node in after.items():
                if isinstance(node, File) and before.get(path) != node:
                    calls.append(("write_file", {"path": path, "content": node.data.decode("utf-8")}))
            gone = [path for path in before if path not in after and isinstance(before[path], File)]
            if gone:
                calls.append(("run_bash", {"command": "rm -f -- " + " ".join(f"'{path}'" for path in gone)}))
        calls.append(("submit_stage", {"summary": f"{self.name} at {step.node}"}))
        parts = [{"functionCall": {"name": name, "args": args}} for name, args in calls]
        return Reply({"role": "model", "parts": parts}, "STOP", self.name,
                     {"prompt": 0, "cached": 0, "output": 0, "thoughts": 0}, 0)
