"""Show one stored turn so that a person can judge it: conversation, changed files, failed checks."""
from __future__ import annotations

import difflib
import json
from collections.abc import Iterator
from typing import Any

from swefork.analysis.outcomes import Attempt, Submission
from swefork.checkpoints import Store
from swefork.sandbox.tree import File

_CODE = {"write_file": "content", "run_bash": "command", "submit_stage": "summary", "ask_user": "question"}


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else f"{text[:limit].rstrip()}\n[... {len(text) - limit} more characters]"


def _fenced(text: str) -> str:
    fence = "````" if "```" in text else "```"
    return f"{fence}\n{text.rstrip()}\n{fence}"


def _call(name: str, args: dict[str, Any], limit: int) -> str:
    where = f" `{args['path']}`" if "path" in args else ""
    if name == "edit_file":
        change = "\n".join([*(f"- {line}" for line in str(args.get("old_text", "")).splitlines()),
                            *(f"+ {line}" for line in str(args.get("new_text", "")).splitlines())])
        return f"**{name}**{where}\n{_fenced(_short(change, limit))}"
    if (key := _CODE.get(name)) in args:
        return f"**{name}**{where}\n{_fenced(_short(str(args[key]), limit))}"
    rest = {key: value for key, value in args.items() if key != "path"}
    return f"**{name}**{where}" + (f" {json.dumps(rest, ensure_ascii=False)}" if rest else "")


def _result(response: dict[str, Any], limit: int) -> str:
    text = response.get("text")
    if text is None:
        text = "\n".join(f"{key}: {value}" for key, value in response.items())
    return f"Result:\n{_fenced(_short(str(text), limit))}"


def conversation(contents: list[dict[str, Any]], limit: int) -> Iterator[str]:
    for place, item in enumerate(contents):
        for part in item["parts"]:
            if place == 0 and "functionResponse" in part:
                continue  # Results of the turn before. Until protocol 5 they were sent together with the message.
            if "functionCall" in part:
                yield _call(part["functionCall"]["name"], part["functionCall"].get("args") or {}, limit)
            elif "functionResponse" in part:
                yield _result(part["functionResponse"]["response"], limit)
            elif "text" in part:
                who = "User" if item["role"] == "user" else "Agent, thinking" if part.get("thought") else "Agent"
                yield f"**{who}:** {_short(part['text'], 4 * limit)}"


def difference(store: Store, before: str | None, after: str, start: dict[str, bytes]) -> str:
    """Unified diff of the project between two stored trees. ``start`` is used if there is no earlier one."""
    def files(tree: str) -> dict[str, bytes]:
        return {path: node.data for path, node in store.get_tree(tree).under("workspace").items()
                if isinstance(node, File) and not path.startswith(".git/")}
    old, new = files(before) if before else start, files(after)
    lines: list[str] = []
    for path in sorted(old.keys() | new.keys()):
        if old.get(path) != new.get(path):
            left, right = (side.get(path, b"").decode("utf-8", "replace").splitlines() for side in (old, new))
            lines += difflib.unified_diff(left, right, f"a/{path}", f"b/{path}", lineterm="", n=2)
    return "\n".join(lines)


def faults(attempt: Attempt, look: Submission) -> Iterator[str]:
    """What is wrong with a submission, with the value that was seen and what the check asks for."""
    if look.grade is None:
        yield "- the workspace could not be taken over"
        return
    for name in sorted(look.grade.violations):
        check, verdict = attempt.family.checks[name], look.verdicts[name]
        rule = attempt.family.rules[check.binding.rule]
        if name in look.grade.stale:
            yield f"- `{name}` ({rule.role}): the behavior that was replaced is still there"
        else:
            yield (f"- `{name}` ({rule.role}): {verdict.status}, saw `{_short(repr(verdict.seen), 400)}`, "
                   f"wanted {check.judge} `{_short(repr(check.expected), 400)}`")


def transcript(attempt: Attempt, store: Store, limit: int = 1200) -> str:
    """The whole turn as Markdown."""
    record = attempt.record
    parts = [f"# {attempt.model}, {attempt.family.slug}, {attempt.node}, repetition {attempt.rep}",
             f"{attempt.attribution}; {record['spent']['requests']} requests; "
             f"{len(record['submissions'])} submission(s); played by the "
             f"{'script' if attempt.scripted else 'model'}"]
    parts += ["## Conversation", *conversation(record["conversation"], limit)]
    before = attempt.parent.last.tree if attempt.parent else None
    looks = [attempt.first] if attempt.first is attempt.last else [attempt.first, attempt.last]
    for number, look in enumerate(looks, 1):
        change = difference(store, before, look.tree, attempt.family.start.files())
        said = {True: "satisfied", False: "not satisfied", None: "not asked"}[look.approved]
        parts += [f"## Submission {number}: ended by {look.how}, user {said}", _fenced(change or "(no file changed)"),
                  "\n".join(faults(attempt, look)) or "All checks that count are right."]
        before = look.tree
    return "\n\n".join(parts) + "\n"
