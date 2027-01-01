"""Agents: a live Gemini model, or a script that plays a known behavior.

Both answer a conversation with one model turn in the same wire format, so scripted
controls run through exactly the same tools, user and grading as live models.
"""
from __future__ import annotations

import itertools
import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any, Protocol

from swefork.llm.gemini import AttemptBudget, GeminiClient, Reply
from swefork.llm.guard import MAX_OUTPUT_TOKENS
from swefork.sandbox.tree import File, Tree
from swefork.tools import ASK, DECLARATIONS, SUBMIT
from swefork.trajectory import NODES

SYSTEM_PROMPT = """\
You are a software engineer working on a Python project in /workspace. The user sends one request at a time. \
Use the tools to look at the project, change it and run commands. There is no network access, and only the Python \
standard library is installed. When you have finished a request, call submit_stage with a short summary. The user \
then looks at the result and may send another request.

You have at most {replies} replies for each message of the user. After that the user looks at the workspace as it is. \
One reply can contain several tool calls, so make calls that do not depend on each other together, for example to \
read several files at once."""

NUDGE = "If you have finished, please call submit_stage. Otherwise go on."

# The free tier refuses every Gemma prompt above 16,000 tokens. This many characters stay below that.
LONG = 36_000
GONE = "[No longer shown, because the conversation has become too long. Call the tool again if you need this.]"

# Google's documented placeholder for function calls that Gemini did not write itself.
NOT_BY_GEMINI = "skip_thought_signature_validator"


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


def _closing_words(items: list[dict[str, Any]]) -> str:
    """What the user read when the agent had finished: its summary, or its last reply without a tool call."""
    last = next((item["parts"] for item in reversed(items) if item["role"] == "model"), [])
    calls = [part["functionCall"] for part in last if "functionCall" in part]
    if calls:
        return next((str((c.get("args") or {}).get("summary") or "") for c in calls if c.get("name") == SUBMIT), "")
    return "".join(part.get("text", "") for part in last if not part.get("thought"))


def _questions(items: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    """What the agent asked the user, and the answers."""
    for item in items:
        asked = [part for part in item["parts"]
                 if (part.get("functionCall") or part.get("functionResponse") or {}).get("name") == ASK]
        if asked:
            yield {**item, "parts": asked}


def as_the_user_saw_it(contents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Earlier messages with the agent's questions and closing words, but without the rest of its tool use.

    Everything since the latest message of the user stays complete. The free tier accepts only
    16,000 input tokens a minute for Gemma, and with all tool calls an episode is longer than that.
    """
    starts = [i for i, item in enumerate(contents)
              if item["role"] == "user" and any(part.get("text", NUDGE) != NUDGE for part in item["parts"])]
    short: list[dict[str, Any]] = []
    for start, end in itertools.pairwise(starts):
        short += [contents[start], *_questions(contents[start + 1:end])]
        if words := _closing_words(contents[start + 1:end]).strip():
            short.append({"role": "model", "parts": [{"text": words}]})
    return short + contents[starts[-1]:]


def _without_reasoning_before(place: int, contents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [item if i >= place or item["role"] == "user" else
            {**item, "parts": [part for part in item["parts"] if not part.get("thought")]}
            for i, item in enumerate(contents)]


def without_old_reasoning(contents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop the reasoning that came before the latest user message.

    Gemma's model card: "Thoughts from previous model turns must not be added before the next
    user turn begins", except within a chain of tool calls.
    """
    return _without_reasoning_before(max((i for i, item in enumerate(contents) if item["role"] == "user" and any(
        "text" in part for part in item["parts"])), default=0), contents)


def _without_results(item: dict[str, Any]) -> dict[str, Any]:
    """Replace what tools returned, but not what the user answered, and nothing that is short anyway."""
    def shorter(part: dict[str, Any]) -> dict[str, Any]:
        result = part.get("functionResponse")
        if not result or result["name"] == ASK or len(json.dumps(result["response"])) < 2 * len(GONE):
            return part
        return {"functionResponse": {**result, "response": {"text": GONE}}}
    return {**item, "parts": [shorter(part) for part in item["parts"]]}


def made_to_fit(contents: list[dict[str, Any]], limit: int = LONG) -> list[dict[str, Any]]:
    """Make room in a turn that has become too long, always in the same order.

    First all reasoning goes except that of the latest reply, then the results of tools, the
    oldest first. What the user says, what the agent did and the results of its three latest
    replies always stay.
    """
    def too_long() -> bool:
        return len(json.dumps(contents, ensure_ascii=False)) > limit

    replies = [i for i, item in enumerate(contents) if item["role"] == "model"]
    if too_long() and replies:
        contents = _without_reasoning_before(replies[-1], contents)
        for place in range(replies[-3] if len(replies) > 2 else 0):
            if not too_long():
                break
            contents = [*contents[:place], _without_results(contents[place]), *contents[place + 1:]]
    return contents


class GeminiAgent:
    def __init__(self, client: GeminiClient, model: str, thinking: str | None = None, *, replies: int,
                 purpose: str = "live") -> None:
        self.client, self.model, self.thinking, self.purpose = client, model, thinking, purpose
        self.system_prompt = SYSTEM_PROMPT.format(replies=replies)
        self.short_history = model.startswith("gemma")

    def describe(self) -> dict[str, Any]:
        return {"kind": "gemini", "model": self.model, "thinking": self.thinking or "model default",
                "system_prompt": self.system_prompt, "tools": DECLARATIONS, "max_output_tokens": MAX_OUTPUT_TOKENS,
                "history": "complete" if not self.short_history else "earlier turns without tool use, except "
                f"questions; beyond {LONG} characters also without old reasoning and the oldest results"}

    def reply(self, contents: list[dict[str, Any]], step: Step, budget: AttemptBudget, run_key: str) -> Reply:
        config: dict[str, Any] = {"maxOutputTokens": MAX_OUTPUT_TOKENS}
        if self.thinking:
            config["thinkingConfig"] = {"thinkingLevel": self.thinking}
        if self.short_history:
            contents = made_to_fit(without_old_reasoning(as_the_user_saw_it(contents)))
        body = {"systemInstruction": {"parts": [{"text": self.system_prompt}]}, "contents": contents,
                "tools": [{"functionDeclarations": DECLARATIONS}], "generationConfig": config}
        return self.client.generate(self.model, body, purpose=self.purpose, budget=budget, run_key=run_key)


Plan = Callable[[str], Tree | None]  # Turn id to the workspace that the script wants to have then.


Calls = list[tuple[str, dict[str, Any]]]  # Name and arguments of each tool call.


class ScriptedAgent:
    """Writes prepared files with the normal tools, then submits. Costs nothing.

    ``before`` and ``after`` are shell commands to run around the changes. A ``patient`` script
    reads every file before it changes it, and hands over only when it has seen the results. A
    live model that takes over from a script goes on in the way it sees.
    """

    def __init__(self, name: str, start: Tree, plan: Plan, *, before: tuple[str, ...] = (),
                 after: tuple[str, ...] = (), summary: str = "Done.", patient: bool = False) -> None:
        self.name, self._start, self._plan = name, start, plan
        self._before, self._after, self._summary, self._patient = before, after, summary, patient

    def describe(self) -> dict[str, Any]:
        return {"kind": "scripted", "model": self.name}

    def _wanted(self, node: str | None) -> Tree:
        """The script's workspace after ``node``; unchanged turns inherit from their parent."""
        if node is None:
            return self._start
        return self._plan(node) or self._wanted(NODES[node].parent)

    def _turn(self, node: str) -> list[Calls]:
        """All replies of one turn."""
        before, after = self._wanted(NODES[node].parent), self._wanted(node)
        new = {path: file.data.decode("utf-8") for path, file in after.items()
               if isinstance(file, File) and before.get(path) != file}
        gone = [path for path in before if path not in after and isinstance(before[path], File)]
        work: Calls = [("run_bash", {"command": command}) for command in self._before]
        work += [("write_file", {"path": path, "content": text}) for path, text in new.items()]
        if gone:
            work.append(("run_bash", {"command": "rm -f -- " + " ".join(f"'{path}'" for path in gone)}))
        work += [("run_bash", {"command": command}) for command in self._after]
        if not self._patient:
            return [[*work, ("submit_stage", {"summary": self._summary})]]
        look: Calls = [("read_file", {"path": path}) for path in new if path in before]
        summary = f"Changed {', '.join([*new, *gone])}. {self._summary}"
        return [calls for calls in (look, work, [("submit_stage", {"summary": summary})]) if calls]

    def reply(self, contents: list[dict[str, Any]], step: Step, budget: AttemptBudget, run_key: str) -> Reply:
        replies = self._turn(step.node)
        if step.correction:  # A script has nothing to add after a complaint.
            replies = [replies[-1][-1:]]
        calls = replies[min(step.index, len(replies) - 1)]
        parts: list[dict[str, Any]] = [{"functionCall": {"name": name, "args": args}} for name, args in calls]
        parts[0]["thoughtSignature"] = NOT_BY_GEMINI
        return Reply({"role": "model", "parts": parts}, "STOP", self.name,
                     {"prompt": 0, "cached": 0, "output": 0, "thoughts": 0}, 0)
