"""Reader for AgentLogs: coding tasks for a cloud agent on GitHub, most of them given by people.

In this corpus a *task* is a conversation about one pull request and a *session* is one request in it. The metadata
covers every task. The words are only in the logs (63 GB), so the text stage reads a random sample of their row groups.
"""
from __future__ import annotations

import html
import random
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from swefork.traces.clean import AGENT, drop_memories, own_words
from swefork.traces.corpora import OpenDataset
from swefork.traces.talk import Talk, Turn

if TYPE_CHECKING:
    import duckdb

LOGS = "agent_session_logs"
LOG_FILES, GROUPS_PER_FILE, ROWS_PER_GROUP = 505, 5, 30_000
LOG_GROUPS = 2_522  # The last file has only two.
# These row groups were read by hand before this code existed, so they can only serve development.
OPENED = (633, 909, 1_252, 1_715, 2_086, 2_139)
SAMPLE_SEED, MORE_DEVELOPMENT_GROUPS, AUDIT_GROUPS = 20270101, 20, 200
# Rows are stored in the order of entry_index, so the code relies on their place in the file.
LOG_COLUMNS = ("session.id", "entry_index", "data.role", "data.source", "data.content")
METADATA = {
    "agent_tasks": ("id", "repository.full_name", "pull_request_artifacts"),
    "agent_sessions": ("id", "session_index", "task.id", "pull_request_artifact.id", "workflow_run.id", "state",
                       "event.type", "prompt"),
    "workflow_runs": ("id", "head.sha"),
    "repositories": ("full_name", "license"),
}

COMMENT_EVENTS = ("pull_request_comment", "pull_request_comment_non_copilot_pull_request")
REVIEW_EVENTS = ("pull_request_review", "pull_request_review_non_copilot_pull_request")
# A later request that somebody must have typed.
TYPED_EVENTS = (*COMMENT_EVENTS, *REVIEW_EVENTS, "agent_task_post_session_steering", "ios_mobile_mission_control",
                "android_mobile_mission_control")
# Started by a button, a schedule or another program.
AUTOMATIC_EVENTS = (
    "review-request", "fix_failed_workflow", "fix-failed-workflow", "code_review_fix_with_copilot",
    "code_review_fix_batch_with_copilot", "code_quality_ai_findings", "code_scanning_ai_findings",
    "code_scanning_autofix", "code_quality_autofix", "alert_agent_assignment", "code_scanning_alerts_assignment",
    "scheduled-workflow", "interval_triggered", "workflow_run_failure", "copilot-autodev", "coverage_agent",
    "copilot-dreams.skills-forge", "sentry", "agent_merge", "propose_work")
API_EVENT = "api_call_received"  # Undocumented. Counted as automatic; the result also says what changes if it is not.

PERMISSIVE = (
    "MIT License", "MIT No Attribution", "Apache License 2.0", "BSD 2-Clause Simplified License",
    "BSD 3-Clause New or Revised License", "BSD 3-Clause Clear License", "BSD 4-Clause Original or Old License",
    "BSD Zero Clause License", "BSD-2-Clause Plus Patent License", "ISC License", "The Unlicense", "zlib License",
    "Creative Commons Zero v1.0 Universal", "Boost Software License 1.0", "Blue Oak Model License 1.0.0",
    "Do What The F*ck You Want To Public License", "Universal Permissive License v1.0", "PostgreSQL License",
    "Mulan Permissive Software License, Version 2", "Academic Free License v3.0",
    "Educational Community License v2.0")
UNRECOGNISED = "Other"  # There is a licence, but GitHub could not tell which. It may well be a permissive one.

# What the product writes when somebody presses a button. Compared after cleaning.
CANNED = re.compile(
    r"(?:open a new pull request to )?apply changes based on (?:the comments in )?this (?:feedback|thread)"
    r"|(?:resolve the merge conflicts|debug workflow failures) in this pull request"
    r"|fix the code for all comments in this review (?:thread|comment) ?\..*"
    r"beyond what is described in the linked review (?:thread|comment)\.",
    re.I | re.S)
# The platform sometimes loses the tag that ends a comment. Then the next tag ends it, and the line of dashes before.
_NEXT_TAG = (r"<comment_(?:new|old|thread)\b|</(?:comment_new|comment_thread|comment_thread_resolved|pr_reviews"
             r"|pr_comments|comments|problem_statement)>")
_NEW_COMMENT = re.compile(r"<comment_new>\s*(?:<comment_id>(.*?)</comment_id>)?\s*<author>(.*?)</author>"
                          rf"((?:(?!{_NEXT_TAG}).)*)(</comment_new>)?", re.S)
_REVIEW_ZONE = re.compile(r"<(pr_reviews|comment_thread|comment_thread_resolved)>.*?</\1>", re.S)
_STEERING = re.compile(r"<new_requirement>(.*?)</new_requirement>", re.S)


@dataclass(frozen=True, slots=True)
class Task:
    """What the metadata says about one conversation, and its words if it is in the text sample."""

    id: str
    repository: str
    sessions: int
    pull_requests: int
    human_sessions: int
    typed_followups: int
    with_head_commit: int
    completed: int
    licence: str | None
    talk: Talk | None = None


def connect(dataset: OpenDataset) -> duckdb.DuckDBPyConnection:
    """Load the needed metadata columns of every task and session into memory."""
    import duckdb  # The only dependency beyond the package's own, so it is asked for as late as possible.

    con = duckdb.connect()
    con.execute("set threads = 2")
    con.execute("set memory_limit = '2GB'")
    for table, columns in METADATA.items():
        paths = [str(dataset.columns(path, columns)) for path in sorted(dataset.files)
                 if path.startswith(f"{table}/") and path.endswith(".parquet")]
        con.execute(f"create view raw_{table} as select * from read_parquet({paths!r})")
    con.execute("""
        create table session as
        select s.id, s.session_index as position, s.task.id as task, s.pull_request_artifact.id as pull_request,
               s.state = 'completed' as completed, s.event.type as event, s.prompt,
               r.head.sha is not null as has_head_commit
        from raw_agent_sessions s left join raw_workflow_runs r on r.id = s.workflow_run.id""")
    con.execute("""
        create table task as
        select t.id, lower(t.repository.full_name) as repository,
               [x.id for x in t.pull_request_artifacts] as pull_requests, l.licence
        from raw_agent_tasks t left join (
            select lower(full_name) as repository, any_value(license) as licence from raw_repositories group by 1) l
          on l.repository = lower(t.repository.full_name)""")
    return con


def load_tasks(con: duckdb.DuckDBPyConnection, *, api_is_typed: bool = False) -> list[Task]:
    """Every task with the facts that the metadata gates need, in a fixed order."""
    automatic = AUTOMATIC_EVENTS if api_is_typed else (*AUTOMATIC_EVENTS, API_EVENT)
    typed = (*TYPED_EVENTS, API_EVENT) if api_is_typed else TYPED_EVENTS
    rows = con.execute("""
        with mark as (
            select *, event is not null and not list_contains(?, event) as human from session),
        numbered as (
            select *, sum(human::int) over (partition by task order by position rows unbounded preceding) as nth_human
            from mark),
        per_task as (
            select task, count(*) as sessions, sum(human::int) as human,
                   sum((human and nth_human > 1 and list_contains(?, event))::int) as typed_followups,
                   sum(has_head_commit::int) as with_head_commit, sum(completed::int) as completed
            from numbered group by task),
        pull_request as (
            select task, count(distinct id) as pull_requests from (
                select task, pull_request as id from session union all
                select id as task, unnest(pull_requests) as id from task) where id is not null group by task)
        select t.id, t.repository, coalesce(s.sessions, 0), coalesce(p.pull_requests, 0), coalesce(s.human, 0),
               coalesce(s.typed_followups, 0), coalesce(s.with_head_commit, 0), coalesce(s.completed, 0), t.licence
        from task t left join per_task s on s.task = t.id left join pull_request p on p.task = t.id
        order by t.id""", [list(automatic), list(typed)]).fetchall()
    return [Task(*row) for row in rows]


def comments_to_agent(prompt: str, event: str) -> list[tuple[str, str]]:
    """Id and text of the new human comments that started a session, read from the prompt the platform wrote.

    Other people also talk in a pull request. Comments that address the agent count, and in a review the review's
    own comments. Without either, the new comments are all there is, and one of them started the session.
    """
    found, addressed = [], []
    zones = [match.span() for match in _REVIEW_ZONE.finditer(prompt)] if event in REVIEW_EVENTS else []
    for match in _NEW_COMMENT.finditer(prompt):
        said = match[3] if match[4] else match[3].rpartition("\n----")[0] or match[3]
        comment, author, text = match[1] or "", match[2].strip(), html.unescape(said).strip()
        if not author.startswith("@") or AGENT.match(author):
            continue  # Apps have no leading @.
        found.append((comment or text, text))
        if AGENT.search(text) or any(start <= match.start() < end for start, end in zones):
            addressed.append(found[-1])
    return addressed or found


def first_request(prompt: str) -> str:
    """Title and description of the issue, or the bare problem statement, from the platform's prompt."""
    parts = [match[1] for tag in ("issue_title", "issue_description")
             if (match := re.search(rf"<{tag}>(.*?)</{tag}>", prompt, re.S))]
    if not parts and (match := re.search(r"<problem_statement>(.*?)</problem_statement>", prompt, re.S)):
        parts = [match[1]]
    return html.unescape("\n\n".join(part.strip() for part in parts))


def _turn(session: str, texts: Iterable[str]) -> Turn:
    """One request. Button texts and repetitions inside it add no words."""
    texts = list(texts)
    words = dict.fromkeys(own_words(text) for text in texts)
    return Turn(session, "\n\n".join(texts), "\n".join(part for part in words if part and not CANNED.fullmatch(part)))


def build_talk(sessions: Iterable[tuple[str, str | None, str | None]], rows: dict[str, list[tuple[str | None, str]]],
               *, api_is_typed: bool = False) -> Talk:
    """Collect the human turns of one task.

    ``sessions`` holds id, event and recorded prompt in order; ``rows`` the user rows of each session's log. The first
    user row without a source is the platform's prompt. Rows from a ``command`` source are typed while the agent works.
    """
    seen: set[str] = set()
    turns: list[Turn] = []
    complete = True
    for session, event, recorded in sessions:
        prompt = drop_memories(next((text for source, text in rows.get(session, ()) if source is None), ""))
        if event is not None and event not in AUTOMATIC_EVENTS and (api_is_typed or event != API_EVENT):
            if event in COMMENT_EVENTS + REVIEW_EVENTS:
                comments = comments_to_agent(prompt, event)
                texts = [text for comment, text in comments if comment not in seen] if comments else [recorded or ""]
                complete = complete and bool(comments or recorded)
                seen.update(comment for comment, _ in comments)
            else:
                texts = [recorded or first_request(prompt)]
                complete = complete and bool(texts[0].strip())
            turns.append(_turn(session, texts))
        for source, text in rows.get(session, ()):
            if source and source.startswith("command") and f"{source} {text}" not in seen:
                seen.add(f"{source} {text}")
                match = _STEERING.search(text)
                turns.append(_turn(session, [html.unescape(match[1] if match else text).strip()]))
    return Talk(tuple(turns), complete)


def row_groups() -> tuple[list[int], list[int]]:
    """Row groups of the logs, numbered through all files: those for development, and those for the results and audit.

    All groups that were not opened by hand are shuffled once. Every one of them had the same chance to be audited.
    """
    rest = [number for number in range(LOG_GROUPS) if number not in OPENED]
    random.Random(SAMPLE_SEED).shuffle(rest)
    audit = rest[MORE_DEVELOPMENT_GROUPS:MORE_DEVELOPMENT_GROUPS + AUDIT_GROUPS]
    return [*OPENED, *rest[:MORE_DEVELOPMENT_GROUPS]], audit


def log_group(dataset: OpenDataset, number: int) -> tuple[Path, int]:
    """Local copy of the needed columns of one row group, and the group's place in its file."""
    shard, group = divmod(number, GROUPS_PER_FILE)
    path = f"{LOGS}/part_{shard:05d}_of_{LOG_FILES:05d}.parquet"
    return dataset.columns(path, LOG_COLUMNS, group), group


def read_group(con: duckdb.DuckDBPyConnection, path: Path, group: int, *,
               api_is_typed: bool = False) -> dict[str, Talk]:
    """Conversations whose logs begin in this row group.

    The log of a task is one run of rows, so every task begins in exactly one group. The first task of a group is left
    out because it may have begun in the group before. The last one may be cut, and then its words are not complete.
    """
    con.execute("""
        create or replace temp table log as
        select session.id as session, file_row_number as row, data.source as source,
               case when data.role = 'user' then array_to_string([x.text for x in data.content], chr(10)) end as said
        from read_parquet(?, file_row_number = true) where file_row_number >= ? and file_row_number < ?""",
                [str(path), group * ROWS_PER_GROUP, (group + 1) * ROWS_PER_GROUP])
    begun = [task for task, _ in con.execute("""
        select s.task, min(l.row) as first from log l join session s on s.id = l.session
        group by s.task order by first""").fetchall()][1:]
    sessions: dict[str, list[tuple[str, str | None, str | None]]] = {task: [] for task in begun}
    for task, *session in con.execute("""
            select task, id, event, prompt from session where list_contains(?, task) order by task, position""",
                                      [begun]).fetchall():
        sessions[task].append(tuple(session))
    rows: dict[str, list[tuple[str | None, str]]] = {}
    for session, source, said in con.execute(
            "select session, source, said from log where said is not null order by row").fetchall():
        rows.setdefault(session, []).append((source, said))
    return {task: build_talk(of_task, rows, api_is_typed=api_is_typed) for task, of_task in sessions.items()}
