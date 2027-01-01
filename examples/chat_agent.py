"""An agent for models that run on your own machine behind a chat-completions API: Ollama, llama.cpp, vLLM and others.

    export CHAT_URL=http://localhost:11434/v1 CHAT_MODEL=<name of the model>
    swefork play my-model examples/chat_agent.py:agent helpdesk_portal

It refuses to talk to any other machine, because nothing in this repository may ever cause a bill. For a model
somewhere else, copy this file and change what you need. docs/OWN_AGENT.md explains the interface.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlsplit

from swefork.agents import SYSTEM_PROMPT, Step
from swefork.llm.gemini import AttemptBudget, Reply
from swefork.llm.guard import MAX_OUTPUT_TOKENS
from swefork.tools import DECLARATIONS

TOOLS = [{"type": "function", "function": {"parameters": {"type": "object", "properties": {}}, **tool}}
         for tool in DECLARATIONS]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any) -> None:
        """Following it could lead to another machine. Now it is an error."""


DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)  # Also without a proxy.


def to_messages(system_prompt: str, contents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The conversation as a chat API wants it. There, every result has to name the call that it belongs to."""
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    waiting: list[str] = []
    for number, item in enumerate(contents):
        text = "\n\n".join(part["text"] for part in item["parts"] if part.get("text"))
        if item["role"] == "model":
            calls = [part["functionCall"] for part in item["parts"] if "functionCall" in part]
            waiting = [f"call_{number}_{i}" for i in range(len(calls))]
            message: dict[str, Any] = {"role": "assistant", "content": text}
            if calls:
                message["tool_calls"] = [
                    {"id": name, "type": "function",
                     "function": {"name": call["name"], "arguments": json.dumps(call.get("args") or {})}}
                    for name, call in zip(waiting, calls, strict=True)]
            messages.append(message)
            continue
        for part in item["parts"]:
            if "functionResponse" in part:
                messages.append({"role": "tool", "tool_call_id": waiting.pop(0),
                                 "content": json.dumps(part["functionResponse"]["response"], ensure_ascii=False)})
        if text:
            messages.append({"role": "user", "content": text})
    return messages


def to_parts(message: dict[str, Any]) -> list[dict[str, Any]]:
    """The answer of the model in the form in which SWE-Fork stores conversations."""
    parts: list[dict[str, Any]] = [{"text": message["content"]}] if message.get("content") else []
    for call in message.get("tool_calls") or []:
        args = json.loads(call["function"].get("arguments") or "{}")
        if not isinstance(args, dict):
            raise ValueError("the arguments of a call must be an object")
        parts.append({"functionCall": {"name": call["function"]["name"], "args": args}})
    return parts


class ChatAgent:
    def __init__(self, url: str, model: str, replies: int) -> None:
        if urlsplit(url).hostname not in ("localhost", "127.0.0.1", "::1"):
            raise SystemExit(f"{url} is not on this machine, and this example talks to no other one")
        self.url, self.model = url.rstrip("/") + "/chat/completions", model
        self.system_prompt = SYSTEM_PROMPT.format(replies=replies)

    def describe(self) -> dict[str, Any]:
        return {"kind": "chat", "model": self.model, "system_prompt": self.system_prompt, "tools": DECLARATIONS,
                "max_output_tokens": MAX_OUTPUT_TOKENS}

    def reply(self, contents: list[dict[str, Any]], step: Step, budget: AttemptBudget, run_key: str) -> Reply:
        body = {"model": self.model, "messages": to_messages(self.system_prompt, contents), "tools": TOOLS,
                "max_tokens": MAX_OUTPUT_TOKENS}  # As in the paper. A small model that goes in circles would never end.
        request = urllib.request.Request(self.url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        started = time.monotonic()
        try:
            with DIRECT.open(request, timeout=1800) as response:
                answer = json.load(response)
        except OSError as problem:  # Nobody is there, or the server says no and why.
            why = problem.read().decode(errors="replace") if isinstance(problem, HTTPError) else ""
            raise SystemExit(f"{self.url}: {problem} {why[:500]}".rstrip()) from None
        latency = round(1000 * (time.monotonic() - started))
        choice, used = answer["choices"][0], answer.get("usage") or {}
        try:
            parts, finish = to_parts(choice["message"]), str(choice.get("finish_reason"))
        except ValueError:  # Broken arguments. An empty reply makes the harness send the same conversation again.
            parts, finish = [], "broken arguments"
        usage = {"prompt": used.get("prompt_tokens", 0), "cached": 0, "output": used.get("completion_tokens", 0),
                 "thoughts": 0}
        return Reply({"role": "model", "parts": parts}, finish, answer.get("model", self.model), usage, latency)


def agent(replies: int) -> ChatAgent:
    model = os.environ.get("CHAT_MODEL")
    if not model:
        raise SystemExit("CHAT_MODEL must name a model of the server")
    return ChatAgent(os.environ.get("CHAT_URL", "http://localhost:11434/v1"), model, replies)
