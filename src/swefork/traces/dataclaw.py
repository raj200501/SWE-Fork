"""Reader for DataClaw: terminal sessions that people exported from their own machines and uploaded.

The uploads overlap. Some are copies of others, sessions continue under the same id, and a resumed session repeats the
history of the one it came from. All of that is merged before anything is counted.
"""
from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from datetime import datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

from swefork.traces.clean import BENCHMARK, own_words
from swefork.traces.corpora import OpenDataset
from swefork.traces.talk import Talk, Turn
from swefork.util.jsonio import sha256_hex

# Text that programs put into the user's role: harness notes, tool output, summaries, prompts for sub-agents, timers.
INJECTED = re.compile(
    r"\s*(?:<(?:system-reminder|ide_|task-notification|local-command|command-name|bash-|environment_context|permissions"
    r"|user_instructions|instructions|turn_aborted|collaboration_mode|skill|subagent_notification|user-prompt-submit-hook"
    r"|persisted-output|new-diagnostics|agent-message|teammate-message|cross-session-message|fork-boilerplate"
    r"|conversation_history|available-deferred-tools)"
    r"|\[(?:Request interrupted|Image: |SUGGESTION MODE|Function Response|cron:)"
    r"|This session is being continued|Implement the following plan:|Base directory for this skill:|Stop hook feedback"
    r"|Your task is to (?:create a detailed summary|do a deep investigation)|Caveat: The messages below|System: "
    r"|# AGENTS\.md instructions|Please analyze this codebase and create a|A session-scoped Stop hook"
    r"|(?:Pre|Post)ToolUse:|The user stepped away|The following is the Codex agent history|The remote ultraplan session"
    r"|Another language model started|No response requested|CRITICAL: Respond with TEXT ONLY|Warning: The maximum"
    r"|<<autonomous-loop|Continue if you have next steps, or stop and ask for clarification"
    r"|(?:Warmup|Tool loaded\.?|Continue from where you left off\.?)\s*$)", re.I)
_INLINE = re.compile(r"<(system-reminder|local-command-caveat|ide_opened_file|ide_selection)>.*?</\1>", re.S | re.I)
_ARGUMENTS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
_IDE_REQUEST = "## My request for Codex:"
_STEERING = re.compile(r"User steering update:\s*<user_input>(.*?)</user_input>.*", re.S)
# File contents that a tool appends to the message of its user.
_ATTACHED = re.compile(r"(?:--- Content from referenced files ---|Called the \w+ tool with the following input:"
                       r"|<file>\s*\d+\|).*", re.S)

DOWNLOAD_LIMIT = 3_000_000_000
DEVELOPMENT_SHARE = 4  # One project in four.
PROMPT_CHARS = 200     # Nobody types two messages of this length within one second.
SAME_MOMENT = 0.01     # Seconds between a command and the stored prompt that it stands for.
EDIT_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit", "apply_patch", "edit", "write", "replace",
                        "write_file", "edit_file_v2", "create_file", "str_replace_editor", "search_replace"})
SHELL_TOOLS = frozenset({"Bash", "bash", "exec_command", "run_shell_command", "shell_command", "exec", "shell",
                         "PowerShell", "run_terminal_command_v2"})
_HOST = r"(?:github|gitlab|gitee|bitbucket|codeberg)\.(?:com|org)"
_NAME = r"[\w.-]+/[\w.-]+"
_REMOTE = re.compile(rf"(?:^|[\s\"'])(?:(?:origin|upstream|fork)\s+|url\s*=\s*)"
                     rf"(?:https?://(?:[^@\s/]+@)?|git@|ssh://git@){_HOST}[/:]{_NAME}"
                     # What git prints when it fetches, pulls or pushes.
                     rf"|^\s*(?:From|To) (?:https?://(?:[^@\s/]+@)?|git@|ssh://git@)?{_HOST}[/:]{_NAME}\s*$", re.M)
_CLONE = re.compile(rf"git clone[^\n]*?{_HOST}[/:]{_NAME}|\bgh (?:pr|issue|repo|run|api|release)\b[^\n]*?"
                    rf"(?:-R |--repo[ =]|repos/){_NAME}")
_COMMIT = re.compile(r"(?:\bcommit |HEAD is now at |HEAD detached at |\[[\w./#-]+(?: \(root-commit\))? )"
                     r"[0-9a-f]{7,40}\b|^(?:\* )?(?:[0-9a-f]{7,12}|[0-9a-f]{40}) (?=\S)", re.M)

# One upload was redacted after export, which also replaced digits outside of strings and inside escapes.
_MARK = "[REDACTED_ENV_VALUE]"
_MARK_AS_NUMBER = re.compile(r"(?<=[:,\[] )[-\d.]*(?:\[REDACTED_ENV_VALUE\][-\d.eE]*)+(?=[,}\]])")
_MARK_IN_ESCAPE = re.compile(r"(?<!\\)((?:\\\\)*)\\u(?![0-9a-f]{4})[0-9a-f]{0,3}\[REDACTED_ENV_VALUE\][0-9a-f]{0,3}",
                             re.I)


@dataclass(frozen=True)
class Session:
    """One conversation with the facts that the gates need."""

    id: str
    upload: str    # Folder name of the upload, "account__name". Only used to group; results never name one.
    project: str
    started: str
    main: bool     # Not the log of a sub-agent and not a benchmark run.
    edits: bool
    repository: bool
    commit: bool
    said: tuple[tuple[str, str], ...]  # (timestamp, text) of every human message, in order.
    talk: Talk | None = None

    @property
    def donor(self) -> str:
        return self.upload.partition("__")[0]

    @property
    def development(self) -> bool:
        """About a quarter of all projects. Detectors were tuned on these only, so the audit leaves them out."""
        return int(sha256_hex(f"{self.upload}|{self.project}".encode())[:8], 16) % DEVELOPMENT_SHARE == 0


def parse_line(line: str) -> tuple[dict[str, Any], bool]:
    """One exported session, and whether its line had to be repaired."""
    try:
        return json.loads(line), False
    except json.JSONDecodeError:
        return json.loads(_MARK_IN_ESCAPE.sub(r"\1 ", _MARK_AS_NUMBER.sub("null", line))), True


def _strings(value: Any) -> Iterator[str]:
    """Every string inside a tool's input or output, as the tool saw it and not as JSON wrote it."""
    if isinstance(value, str):
        yield value.replace(_MARK, ".")
    elif isinstance(value, dict | list):
        for item in value.values() if isinstance(value, dict) else value:
            yield from _strings(item)


def human_messages(messages: Iterable[dict[str, Any]]) -> Iterator[tuple[str, str]]:
    """Time and text of what the person typed. The text is empty if it was only the name of a stored prompt."""
    expansion_at = None
    for message in messages:
        if message.get("role") != "user":
            continue
        time, text = str(message.get("timestamp")), _INLINE.sub("", message.get("content") or "").strip()
        if expansion_at is not None and (
                time == expansion_at or 0 <= _seconds(time) - _seconds(expansion_at) < SAME_MOMENT):
            expansion_at = None
            continue  # This is the stored prompt that the command before it stands for.
        expansion_at = None
        if text.startswith("<command-message>"):
            expansion_at = time
            match = _ARGUMENTS.search(text)
            yield time, match[1].strip() if match else ""
        elif text and not INJECTED.match(text):
            text = _ATTACHED.sub("", _STEERING.sub(r"\1", text.rpartition(_IDE_REQUEST)[2]))
            yield time, text.replace(_MARK, ".").strip().removeprefix("❯").strip()


def _seconds(time: str) -> float:
    """Not a number if the time was redacted or is missing, so that every comparison with it fails."""
    try:
        return datetime.fromisoformat(time).timestamp()
    except ValueError:
        return math.nan


def read_session(row: dict[str, Any], upload: str) -> Session:
    messages = row.get("messages") or []
    edits = repository = commit = False
    for message in messages:
        for call in message.get("tool_uses") or []:
            asked, answered = "\n".join(_strings(call.get("input"))), "\n".join(_strings(call.get("output")))
            shell = call.get("tool") in SHELL_TOOLS
            edits = edits or call.get("tool") in EDIT_TOOLS or (shell and "*** Begin Patch" in asked)
            repository = repository or bool(_REMOTE.search(f"{asked}\n{answered}") or _CLONE.search(asked))
            commit = commit or (shell and "git" in asked and bool(_COMMIT.search(answered)))
    said = tuple(human_messages(messages))
    main = not (row["session_id"].endswith(":subagents") or _parallel_prompts(said)
                or (said and BENCHMARK.search(said[0][1])))
    return Session(row["session_id"], upload, str(row.get("project")), str(row.get("start_time")), main, edits,
                   repository, commit, said)


def _parallel_prompts(said: tuple[tuple[str, str], ...]) -> bool:
    """Is this the log of sub-agents, whose prompts an agent wrote? Only long messages, two of them within a second."""
    times = [_seconds(time) for time, _ in said]
    return all(len(text) >= PROMPT_CHARS for _, text in said) and any(
        after - before < 1 for before, after in pairwise(times))


def merge_parts(sessions: Iterable[Session]) -> list[Session]:
    """Join rows with the same session id: later parts of one conversation, or an older copy of it."""
    parts: dict[str, list[Session]] = {}
    for session in sessions:
        parts.setdefault(session.id, []).append(session)
    merged = []
    for same in parts.values():
        same = sorted(same, key=lambda part: part.started)
        home = next((part for part in same if part.development), same[0])  # What served development stays there.
        merged.append(Session(
            home.id, home.upload, home.project, same[0].started, all(part.main for part in same),
            any(part.edits for part in same), any(part.repository for part in same), any(part.commit for part in same),
            tuple(dict.fromkeys(message for part in same for message in part.said))))
    return merged


def drop_branches(sessions: Iterable[Session]) -> list[Session]:
    """Keep the longest of the sessions of one project that open with the same two human messages.

    Resuming or branching a session copies its history into a new one, and the copied words must not count twice.
    """
    kept: dict[tuple[str, ...], Session] = {}
    for session in sorted(sessions, key=lambda s: (-len(s.said), s.id)):
        opening = tuple(text for _, text in session.said[:2])
        kept.setdefault((session.donor, session.project, *opening) if len(opening) == 2 else (session.id,), session)
    return sorted(kept.values(), key=lambda session: session.id)


def with_talk(session: Session) -> Session:
    turns = tuple(Turn(session.id, text, own_words(text)) for _, text in session.said)
    return replace(session, talk=Talk(turns))


def distinct_files(datasets: Iterable[OpenDataset]) -> dict[tuple[str, ...], tuple[OpenDataset, list[str]]]:
    """Uploads by the checksums of their data files, so that a copy of an earlier upload disappears."""
    found: dict[tuple[str, ...], tuple[OpenDataset, list[str]]] = {}
    for dataset in datasets:
        paths = sorted(path for path in dataset.files if path.endswith(".jsonl"))
        found.setdefault(tuple(sorted(dataset.files[path].checksum for path in paths)), (dataset, paths))
    return found


def size_of(uploads: Iterable[tuple[OpenDataset, list[str]]]) -> int:
    """Bytes in the data files."""
    return sum(dataset.files[path].size for dataset, paths in uploads for path in paths)


def affordable(uploads: Iterable[tuple[OpenDataset, list[str]]]) -> list[tuple[OpenDataset, list[str]]]:
    """As many uploads as fit under the download limit, smallest first."""
    chosen: list[tuple[OpenDataset, list[str]]] = []
    for upload in sorted(uploads, key=lambda upload: (size_of([upload]), upload[0].source.repo)):
        if size_of([*chosen, upload]) <= DOWNLOAD_LIMIT:
            chosen.append(upload)
    return chosen


def read_file(path: Path, upload: str) -> Iterator[tuple[Session, bool]]:
    with open(path, encoding="utf-8") as lines:
        for line in lines:
            if line.strip():
                row, repaired = parse_line(line)
                yield read_session(row, upload), repaired
