"""Builds the two result files: gates, shares with intervals, and what the numbers cannot say."""
from __future__ import annotations

from collections import Counter
from collections.abc import Hashable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from swefork.traces import agentlogs, dataclaw
from swefork.traces.corpora import AGENTLOGS, DATACLAW_TAG, dataclaw_uploads, open_dataset
from swefork.traces.detect import CUES, LABELS, OPENING
from swefork.traces.funnel import Gate, passes_all, ratio, reconcile, run_funnel
from swefork.traces.shares import METHOD, check_intervals, share_in_clusters
from swefork.traces.talk import STORED_CHARS, STORED_USES, Talk, blank_stored_prompts, clusters
from swefork.util.jsonio import digest

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class Conversation:
    """An English conversation with follow-ups, from the part of a corpus that no detector was tuned on."""

    id: str
    cluster: int
    talk: Talk


AGENTLOGS_GATES: tuple[Gate[agentlogs.Task], ...] = (
    Gate("has_session", "Does the conversation have a recorded session?", lambda t: t.sessions > 0),
    Gate("one_pull_request", "Is it about exactly one pull request?", lambda t: t.pull_requests == 1),
    Gate("two_human_requests", "Did people start two or more of its sessions?", lambda t: t.human_sessions >= 2),
    Gate("typed_followup", "Did a person type at least one of the later requests?", lambda t: t.typed_followups >= 1),
    Gate("head_commits", "Is the head commit known for every session?", lambda t: 0 < t.sessions == t.with_head_commit),
    Gate("all_completed", "Did every session complete?", lambda t: 0 < t.sessions == t.completed),
    Gate("permissive_licence", "Does the repository have a permissive licence?",
         lambda t: t.licence in agentlogs.PERMISSIVE),
)
DATACLAW_GATES: tuple[Gate[dataclaw.Session], ...] = (
    Gate("main_session", "Is it a person's session, not the log of a sub-agent or a benchmark run?", lambda s: s.main),
    Gate("two_human_messages", "Are there two or more messages of the person?", lambda s: len(s.talk.turns) >= 2),
    Gate("edits_files", "Does the agent edit a file?", lambda s: s.edits),
    Gate("names_repository", "Does a git or gh command, or what git prints, name a repository on a public host?",
         lambda s: s.repository),
    Gate("shows_commit", "Does the output of a git command show a commit id?", lambda s: s.commit),
)
RECOVERED = Gate("human_text_recovered", "Are the words behind every request of a person known?",
                 lambda u: u.talk is not None and u.talk.complete)
TEXT_GATES = (
    Gate("own_words", "Is anything of a follow-up left after templates and quotes are removed? Links, code and failing "
                      "output leave a placeholder, which counts.",
         lambda u: bool(u.talk and u.talk.followups)),
    Gate("english", "Are more than half of the follow-ups in English?", lambda u: bool(u.talk and u.talk.english)),
    Gate("correction", "Does a follow-up correct the agent?", lambda u: bool(u.talk and u.talk.parts >= 1)),
    Gate("standing_rule", "Does the same or a later one state a standing rule?",
         lambda u: bool(u.talk and u.talk.parts >= 2)),
    Gate("work_after_rule", "Does a later one ask for new work?", lambda u: bool(u.talk and u.talk.parts >= 3)),
    Gate("exception_or_revision_after_rule", "Does a still later one make an exception or a revision?",
         lambda u: bool(u.talk and u.talk.parts >= 4)),
)
DETECTORS = {
    "labels": LABELS, "patterns_sha256": digest({label: cue.pattern for label, cue in CUES.items()}),
    "correction_looks_at_first_characters": OPENING,
    "judged_messages": "follow-ups only, never the first message of a conversation",
    "whole_pattern_in_order": "a correction, a standing rule in the same or a later message, new work in a later one, "
                              "and an exception or a revision in a still later one",
    "stored_prompts_ignored": {"minimum_characters": STORED_CHARS, "minimum_conversations_of_one_owner": STORED_USES}}


def _in_looser_order(talk: Talk) -> bool:
    """All four parts, where only the new work and the exception or revision have to come after the rule.

    Our first count asked for this. We made the order stricter when we had seen the result, so both are reported.
    """
    return talk.has("correction") and talk.after_rule("new_work") and talk.after_rule("scoped_exception", "revision")


def _patterns(talk: Talk) -> dict[str, bool]:
    return {
        "correction_and_rule_in_one_message": any(
            {"correction", "standing_rule"} <= turn.labels for turn in talk.followups),
        "rule_then_new_work": talk.after_rule("new_work"),
        "rule_then_exception": talk.after_rule("scoped_exception"),
        "rule_then_revision": talk.after_rule("revision"),
        "whole_pattern_in_order": talk.parts == 4, "whole_pattern_in_looser_order": _in_looser_order(talk)}


def prevalence(conversations: Sequence[Conversation]) -> dict[str, Any]:
    """Shares that do not depend on the order of any gates."""
    found = [(c.cluster, c.talk, _patterns(c.talk)) for c in conversations]
    sizes = {"conversations": Counter(cluster for cluster, _, _ in found),
             "messages": Counter(cluster for cluster, talk, _ in found for _ in talk.followups)}
    labels = (*LABELS, "new_work")
    return {
        "conversations": len(found), "followup_messages": sizes["messages"].total(),
        "clusters": len(sizes["conversations"]), "share_of_the_largest_cluster": {
            unit: ratio(max(size.values(), default=0), size.total()) for unit, size in sizes.items()},
        "share_of_conversations_with": {
            label: share_in_clusters((cluster, talk.has(label)) for cluster, talk, _ in found) for label in labels},
        "share_of_messages_with": {
            label: share_in_clusters((cluster, label in turn.labels) for cluster, talk, _ in found
                                     for turn in talk.followups) for label in labels},
        "share_of_conversations_with_sequence": {
            name: share_in_clusters((cluster, pattern[name]) for cluster, _, pattern in found)
            for name in (found[0][2] if found else ())},
        "check_of_intervals": {
            f"shares_of_{unit}": check_intervals([*size.values()]) for unit, size in sizes.items()} if found else None}


def _short(funnel: dict[str, Any]) -> dict[str, Any]:
    return {key: funnel[key] for key in ("accepted", "accepted_share", "equation")}


def _conversation(key: str, cluster: int, talk: Talk) -> list[Conversation]:
    return [Conversation(key, cluster, talk)] if talk.complete and talk.followups and talk.english else []


def _words_missing(tasks: Sequence[agentlogs.Task]) -> dict[str, Any]:
    missing = sum(not RECOVERED.passes(task) for task in tasks)
    return {"count": missing, "of": len(tasks), "share": ratio(missing, len(tasks))}


def _licences(tasks: Iterable[agentlogs.Task], rejected: int) -> str:
    """What is behind the rejections at the last gate. It also rejects what has no licence or one that nobody knows."""
    *others, permissive = AGENTLOGS_GATES
    kinds = Counter({None: "none", agentlogs.UNRECOGNISED: "not recognised"}.get(task.licence, "not permissive")
                    for task in tasks if passes_all(others, task) and not permissive.passes(task))
    return reconcile(rejected, dict(sorted(kinds.items())))


def agentlogs_study(data: Path) -> tuple[dict[str, Any], list[Conversation]]:
    """Metadata funnel over every task, text funnel over the tasks in the sampled row groups."""
    dataset = open_dataset(AGENTLOGS, data)
    con = agentlogs.connect(dataset)
    total = con.execute("select count(*) from raw_agent_tasks").fetchone()[0]
    tasks = {task.id: task for task in agentlogs.load_tasks(con)}
    metadata = run_funnel(tasks.values(), AGENTLOGS_GATES, total)
    no_session, *_, licence = (gate["rejected"] for gate in metadata["gates_in_order"])
    other_reading = run_funnel(agentlogs.load_tasks(con, api_is_typed=True), AGENTLOGS_GATES, total)

    development, numbers = agentlogs.row_groups()
    with ThreadPoolExecutor(2) as pool:
        places = list(pool.map(lambda number: agentlogs.log_group(dataset, number), numbers))
    group_of: dict[Hashable, int] = {}
    talks: dict[Hashable, Talk] = {}
    last: set[str] = set()
    for number, (path, group) in zip(numbers, places, strict=True):
        found = agentlogs.read_group(con, path, group)
        talks |= found
        group_of |= dict.fromkeys(found, number)
        last.update([*found][-1:])
    talks = blank_stored_prompts(talks, {task: tasks[task].repository for task in talks})
    sample = [replace(tasks[task], talk=talk) for task, talk in sorted(talks.items())]
    joined = clusters((group_of[task.id], task.repository) for task in sample)
    cluster = {task.id: joined[group_of[task.id]] for task in sample}
    conversations = [c for task in sample for c in _conversation(task.id, cluster[task.id], task.talk)]

    passed = [task for task in sample if passes_all(AGENTLOGS_GATES, task)]
    steps = (RECOVERED, *TEXT_GATES)
    estimates = {gate.name: {"order": count} | share_in_clusters(
        ((cluster[task.id], passes_all(steps[:count], task)) for task in passed), scale=metadata["accepted"])
        for count, gate in enumerate(steps, 1)}
    looser = share_in_clusters(((cluster[task.id], passes_all(steps[:3], task) and _in_looser_order(task.talk))
                                for task in passed), scale=metadata["accepted"])
    result = {
        "schema_version": SCHEMA_VERSION, "corpus": "AgentLogs",
        "dataset": {"id": dataset.source.repo, "revision": dataset.source.revision, "licence": dataset.source.licence,
                    "gated": False, "attribution": "AgentLogs dataset by RISEN Lab, licensed under CC BY 4.0."},
        "unit": "task: one conversation with a cloud agent about a pull request, made of sessions",
        "parameters": {
            "typed_events": sorted(agentlogs.TYPED_EVENTS), "automatic_events": sorted(agentlogs.AUTOMATIC_EVENTS),
            "undocumented_event_counted_as_automatic": agentlogs.API_EVENT,
            "permissive_licences": sorted(agentlogs.PERMISSIVE), "detectors": DETECTORS, "intervals": METHOD},
        "seeds": {"row_groups": agentlogs.SAMPLE_SEED},
        "metadata_funnel": metadata,
        "requests_of_people": reconcile(total, {
            "without a recorded session": no_session,
            "without a session that counts as a person's request": sum(
                task.sessions > 0 and not task.human_sessions for task in tasks.values()),
            "with a person's request": sum(task.human_sessions > 0 for task in tasks.values())}),
        "licences_rejected_by_the_last_gate": _licences(tasks.values(), licence),
        "if_undocumented_event_is_typed": _short(other_reading),
        "text_sample": {
            "what_it_is": "A random sample of row groups of the logs, not the whole corpus. Row groups, joined when "
                          "they share a repository, are the clusters of every interval.",
            "row_groups": {"all": agentlogs.LOG_GROUPS, "development": len(development), "drawn": len(numbers),
                           "drawn_sha256": digest(numbers), "clusters": len(set(joined.values()))},
            "tasks": len(sample), "repositories": len({task.repository for task in sample}),
            "metadata_gates_pass_rate": {
                "population_with_session": ratio(metadata["accepted"], total - no_session),
                "sample": share_in_clusters((cluster[task.id], passes_all(AGENTLOGS_GATES, task)) for task in sample)},
            "funnel": run_funnel(sample, (*AGENTLOGS_GATES, *steps), len(group_of)),
            "words_missing_among_tasks_that_pass_the_metadata_gates": {
                "last_in_its_row_group": _words_missing([task for task in passed if task.id in last]),
                "others": _words_missing([task for task in passed if task.id not in last])},
            "passing_up_to_gate_among_tasks_that_pass_the_metadata_gates": estimates,
            "passing_all_gates_if_the_order_is_looser": {
                "what_it_is": "The order of our first count: a correction anywhere, and after the first rule new work "
                              "and an exception or a revision, in any order.", **looser},
            "prevalence_in_english_conversations_with_followups": prevalence(conversations)},
        "caveats": AGENTLOGS_CAVEATS}
    return result, conversations


def dataclaw_study(data: Path) -> tuple[dict[str, Any], list[Conversation]]:
    """Funnel over all distinct sessions; shares of labels over the projects that served no development."""
    datasets = [open_dataset(source, data) for source in dataclaw_uploads()]
    distinct = dataclaw.distinct_files(datasets).values()
    chosen = dataclaw.affordable(distinct)
    size, size_of_all = dataclaw.size_of(chosen), dataclaw.size_of(distinct)
    rows, repaired = [], 0
    for dataset, paths in chosen:
        for path in paths:
            for session, was_repaired in dataclaw.read_file(dataset.whole_file(path), dataset.folder.parent.name):
                rows.append(session)
                repaired += was_repaired
    merged = dataclaw.merge_parts(rows)
    kept = [dataclaw.with_talk(session) for session in dataclaw.drop_branches(merged)]
    talks = blank_stored_prompts({s.id: s.talk for s in kept}, {s.id: s.donor for s in kept})
    sessions = [replace(session, talk=talks[session.id]) for session in kept]

    donors = {donor: number for number, donor in enumerate(sorted({session.donor for session in sessions}))}
    conversations = [c for s in sessions if s.main and not s.development
                     for c in _conversation(s.id, donors[s.donor], s.talk)]
    largest = Counter(c.cluster for c in conversations).most_common(3)
    without_code = (*DATACLAW_GATES[:-2], *TEXT_GATES)
    development = [session for session in sessions if session.development]
    result = {
        "schema_version": SCHEMA_VERSION, "corpus": "DataClaw",
        "dataset": {
            "id": f"{len(datasets)} personal uploads with the tag {DATACLAW_TAG} on Hugging Face. Their ids are the "
                  "names of people's accounts, so only the pinned revisions are given.",
            "revisions": [dataset.source.revision for dataset in datasets], "licence": "mit", "gated": False},
        "unit": "session: one conversation in a terminal agent",
        "parameters": {"download_limit_bytes": dataclaw.DOWNLOAD_LIMIT, "development_share_of_projects":
                       f"1 in {dataclaw.DEVELOPMENT_SHARE}", "detectors": DETECTORS, "intervals": METHOD},
        "deduplication": {
            "uploads": reconcile(len(datasets), {
                "read": len(chosen), "too large to read": len(distinct) - len(chosen),
                "copies of an earlier upload": len(datasets) - len(distinct)}),
            "bytes_read": size, "bytes_left_out": size_of_all - size,
            "share_of_bytes_left_out": ratio(size_of_all - size, size_of_all), "rows_with_repaired_json": repaired,
            "rows": reconcile(len(rows), {"distinct sessions": len(merged),
                                          "further rows with a known session id": len(rows) - len(merged)}),
            "sessions": reconcile(len(merged), {"kept": len(kept),
                                                "branches or resumed copies": len(merged) - len(kept)})},
        "funnel": run_funnel(sessions, (*DATACLAW_GATES, *TEXT_GATES), len(kept)),
        "if_repository_and_commit_are_not_asked_for": _short(run_funnel(sessions, without_code, len(kept))),
        "of_these_in_projects_that_served_development": {
            "sessions": len(development),
            "accepted": sum(passes_all((*DATACLAW_GATES, *TEXT_GATES), session) for session in development),
            "accepted_if_repository_and_commit_are_not_asked_for": sum(
                passes_all(without_code, session) for session in development)},
        "prevalence_in_english_conversations_with_followups": {
            "what_it_is": "Main sessions in the projects that were not used for development. The clusters of every "
                          "interval are the people who uploaded, and there are few of them.",
            "share_of_the_three_largest_donors": ratio(sum(n for _, n in largest), len(conversations)),
            **prevalence(conversations)},
        "caveats": DATACLAW_CAVEATS}
    return result, conversations


_SHARED_CAVEATS = [
    "The labels come from regular expressions. The audit sample measures their errors; without that correction the "
    "shares are counts of a detector, not of what people meant.",
    "Only follow-up messages are judged. A standing rule in the first message of a conversation is not counted.",
    "New work after a rule need not be work to which the rule applies. The audit sample asks that separately.",
    "An exception or a revision after that need not concern the rule either. Nobody checked whether it does.",
    "Nobody replayed a conversation. Passing all gates means that a conversation has the needed parts, not that it "
    "can be rebuilt as a task.",
]
AGENTLOGS_CAVEATS = [
    *_SHARED_CAVEATS,
    "The corpus holds public GitHub repositories and one product family. People did not opt in.",
    "Logs from before the middle of September 2025 do not contain the prompt. Conversations whose words come from it "
    "fail the gate human_text_recovered.",
    "Some comments under the accounts of people are written by programs. Only signed ones are recognised.",
    "The last conversation of a row group may go on in the next one, which was not read. Most of these fail the gate "
    "human_text_recovered, so the estimated numbers are slightly too low.",
    "The licence is that of the repository when the corpus was collected. Repositories without one, or with one that "
    "GitHub did not recognise, are rejected.",
    "A few repositories occur in the development row groups as well as in the sample. No conversation does.",
]
DATACLAW_CAVEATS = [
    *_SHARED_CAVEATS,
    "This is a convenience sample of a few volunteers, and three of them supply most conversations.",
    "One of them wrote almost half of the messages, so the limits for rare shares of messages are too close. "
    "check_of_intervals says how often they hold.",
    "An export has no field for the repository or the commit. Both show only if a command printed them, and names are "
    "redacted, so the gates names_repository and shows_commit say more about the export than about the work.",
    "Most of the people whose projects are counted here have other projects that served development.",
    "The largest distinct uploads, with most of the bytes, were not read because of the download limit.",
    "Older exports mix logs of sub-agents, whose prompts an agent wrote, with sessions of people. They are recognised "
    "by long prompts that arrive within one second, and a few others may remain.",
]
