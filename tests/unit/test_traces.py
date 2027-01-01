"""The trace funnel, checked on invented conversations only."""
from __future__ import annotations

import hashlib
import json
import math
import re
from itertools import combinations
from pathlib import Path
from statistics import fmean

import pytest

from swefork.analysis.stats import Z95, Interval
from swefork.traces import agentlogs, audit, corpora, dataclaw, results, sample, shares
from swefork.traces.audit import Stratum
from swefork.traces.clean import is_english, mask, own_words
from swefork.traces.corpora import DownloadError, NotOpen, OpenDataset, RemoteFile, Source, open_dataset
from swefork.traces.detect import LABELS, labels_of
from swefork.traces.funnel import DoesNotAddUp, Gate, run_funnel
from swefork.traces.results import Conversation
from swefork.traces.shares import exact, share_in_clusters
from swefork.traces.talk import Talk, Turn, blank_stored_prompts, clusters
from swefork.util.jsonio import canonical, read_json, sha256_hex

ROOT, NOTHING = Path(__file__).resolve().parents[2], "\u2013"


def talk(*messages: str) -> Talk:
    return Talk(tuple(Turn(f"s{i}", text, own_words(text)) for i, text in enumerate(messages)))


# Funnel ------------------------------------------------------------------------------------------

GATES = (Gate("even", "", lambda n: n % 2 == 0), Gate("small", "", lambda n: n < 10),
         Gate("not_four", "", lambda n: n != 4))


def test_every_unit_gets_the_first_gate_it_fails_and_all_gates_are_counted():
    found = run_funnel(range(20), GATES, 20)
    assert found["equation"] == "4 accepted + 10 even + 5 small + 1 not_four = 20"
    assert [(gate["gate"], gate["rejected"], gate["remaining"]) for gate in found["gates_in_order"]] == [
        ("even", 10, 10), ("small", 5, 5), ("not_four", 1, 4)]
    assert [(gate["fails"], gate["fails_no_other_gate"]) for gate in found["multi_flag"]] == [(10, 5), (10, 5), (1, 1)]
    assert found["units_by_number_of_failed_gates"] == {"0": 4, "1": 11, "2": 5, "3": 0}


def test_the_order_of_gates_moves_rejections_but_not_the_result():
    forward, backward = run_funnel(range(20), GATES, 20), run_funnel(range(20), GATES[::-1], 20)
    assert forward["accepted"] == backward["accepted"]
    assert backward["equation"] == "4 accepted + 1 not_four + 10 small + 5 even = 20"


def test_a_lost_unit_stops_the_program():
    with pytest.raises(DoesNotAddUp):
        run_funnel(range(19), GATES, 20)


# Shares ------------------------------------------------------------------------------------------

def test_exact_limits():
    assert exact(0, 20) == Interval(0, pytest.approx(1 - 0.025 ** (1 / 20)))
    assert exact(20, 20) == Interval(pytest.approx(0.025 ** (1 / 20)), 1)
    assert exact(11, 20) == Interval(pytest.approx(0.3152781, abs=1e-7), pytest.approx(0.7694221, abs=1e-7))


@pytest.mark.parametrize(("x", "a", "b"), [(0.3, 2.5, 7.2), (0.9, 12.3, 1.7), (0.05, 3.1, 90.5)])
def test_the_beta_distribution_for_counts_that_are_not_whole(x, a, b):
    places = (x * (i + 0.5) / 20_000 for i in range(20_000))
    area = math.fsum(s ** (a - 1) * (1 - s) ** (b - 1) for s in places) * x / 20_000
    assert shares.beta_below(x, a, b) == pytest.approx(
        area * math.gamma(a + b) / math.gamma(a) / math.gamma(b), rel=1e-6)


def test_units_of_few_clusters_are_worth_less():
    ten = [100] * 10
    students_t = 2.262157  # For nine degrees of freedom.
    # All units of a cluster are the same: there are as many independent ones as clusters, less the one for the mean.
    assert shares.independent_units([100] * 5 + [0] * 5, ten) == pytest.approx(9 * (Z95 / students_t) ** 2, 1e-5)
    # Every cluster is a mirror of the whole, which cannot make them worth more than all their units.
    assert shares.independent_units([50] * 10, ten) == pytest.approx(1000 * (Z95 / students_t) ** 2, 1e-5)
    assert shares.independent_units([50], [100]) == 0  # Nobody can tell how another cluster would look.
    assert shares.independent_units([50, 1], [1000, 2]) < 1e-6


def test_shares_treat_clusters_as_the_unit():
    alike = [(cluster, cluster < 5) for cluster in range(10) for _ in range(100)]
    mixed = [(cluster, place < 50) for cluster in range(10) for place in range(100)]
    wide, narrow = share_in_clusters(alike), share_in_clusters(mixed)
    assert wide["share"] == narrow["share"] == 0.5
    assert wide["high"] - wide["low"] > 0.7 and 0.07 < narrow["high"] - narrow["low"] < 0.08
    assert share_in_clusters(alike, scale=200)["estimated_number"] == {
        "of": 200, "number": 100, "low": round(200 * wide["low"]), "high": round(200 * wide["high"])}
    assert share_in_clusters(reversed(alike)) == wide


def test_shares_of_nothing_and_of_none():
    nothing = share_in_clusters([])
    assert nothing["share"] is None and (nothing["low"], nothing["high"]) == (0, 1)
    never = share_in_clusters((cluster, False) for cluster in range(3))
    assert never["share"] == never["low"] == 0 and never["high"] > 0.5


def test_the_limits_hold_the_true_share_about_as_often_as_they_say(monkeypatch):
    monkeypatch.setattr(shares, "ROUNDS", 400)
    monkeypatch.setattr(shares, "SHARES", (0.1, 0.5))
    found = shares.check_intervals([30] * 40)
    assert found == shares.check_intervals([30] * 40) and len(found["cases"]) == 2 * len(shares.LIKENESS)
    assert 0.9 < found["lowest"] <= found["mean"] < 0.98


# Corpora -----------------------------------------------------------------------------------------

SOURCE = Source("someone/some-data", "a" * 40, "mit")
RECORD = {"id": SOURCE.repo, "sha": SOURCE.revision, "gated": False, "private": False, "tags": ["license:mit"],
          "siblings": [{"rfilename": "a.jsonl", "size": 5, "blobId": hashlib.sha1(b"blob 5\0hello").hexdigest()}]}


@pytest.mark.parametrize("change", [
    {"gated": "auto"}, {"gated": "manual"}, {"gated": True}, {"gated": None}, {"private": True}, {"disabled": True},
    {"sha": "b" * 40}, {"id": "someone/other-data"}, {"tags": ["license:other"]}])
def test_a_dataset_that_is_not_plainly_open_is_refused(tmp_path, change):
    with pytest.raises(NotOpen):
        open_dataset(SOURCE, tmp_path, lambda source: RECORD | change)
    assert not any(tmp_path.iterdir())


def test_a_record_without_the_gated_field_is_refused(tmp_path):
    with pytest.raises(NotOpen):
        open_dataset(SOURCE, tmp_path, lambda source: {k: v for k, v in RECORD.items() if k != "gated"})


def test_the_day_of_a_download_stays_in_the_work_folder(tmp_path):
    open_dataset(SOURCE, tmp_path, lambda source: RECORD)
    assert re.fullmatch(r"20\d\d-\d\d-\d\d", read_json(next(tmp_path.glob("*/*/access.json")))["accessed"])
    for name in ("agentlogs", "dataclaw"):  # With it, the same files would give another result on another day.
        assert "accessed" not in (ROOT / "results" / "traces" / f"{name}.json").read_text()


def test_every_pin_is_a_full_commit():
    revisions = [corpora.AGENTLOGS.revision, *corpora.DATACLAW_PINS.values()]
    assert all(len(revision) == 40 and int(revision, 16) for revision in revisions)
    assert len(set(revisions)) == len(revisions) == 50


def test_personal_uploads_are_found_by_their_tag_and_keep_the_pinned_order(monkeypatch):
    names = ["someone/first", "someone/second"]
    monkeypatch.setattr(corpora, "DATACLAW_PINS", {
        sha256_hex(name.encode())[:16]: digit * 40 for name, digit in zip(names, "12", strict=True)})
    found = corpora.dataclaw_uploads(lambda tag: ["someone/else", *reversed(names)])
    assert [(source.repo, source.revision[0]) for source in found] == [(names[0], "1"), (names[1], "2")]
    with pytest.raises(DownloadError):
        corpora.dataclaw_uploads(lambda tag: names[:1])


def test_downloads_are_compared_with_the_listed_checksum(tmp_path, monkeypatch):
    dataset = open_dataset(SOURCE, tmp_path, lambda source: RECORD)
    monkeypatch.setattr(corpora, "_request", lambda url, byte_range=None: (b"HELLO", ""))
    with pytest.raises(DownloadError):
        dataset.whole_file("a.jsonl")
    monkeypatch.setattr(corpora, "_request", lambda url, byte_range=None: (b"hello", ""))
    assert dataset.whole_file("a.jsonl").read_bytes() == b"hello"


def test_only_the_wanted_columns_are_fetched(tmp_path, monkeypatch):
    duckdb = pytest.importorskip("duckdb")
    remote = tmp_path / "remote.parquet"
    half = 50 * 2048  # DuckDB rounds row groups up to multiples of 2048.
    duckdb.execute(f"copy (select i as number, md5(i::varchar) as filler, struct_pack(text := 'word ' || i) as inner_ "
                   f"from range({2 * half}) t(i)) to '{remote}' (row_group_size {half})")
    fetched = []

    def serve(url, byte_range):
        start, _, end = byte_range.partition("-")
        with open(remote, "rb") as stream:
            first = int(start) if start else remote.stat().st_size - int(end)
            stream.seek(first)
            block = stream.read(int(end) - first + 1 if start else -1)
        fetched.append(len(block))
        return block, f"bytes {first}-{first + len(block) - 1}/{remote.stat().st_size}"

    monkeypatch.setattr(corpora, "_request", serve)
    monkeypatch.setattr(corpora, "TAIL_BYTES", 1 << 14)
    dataset = open_dataset(SOURCE, tmp_path / "data", lambda source: RECORD)
    copy = dataset.columns("remote.parquet", ("number", "inner_.text"), 1)
    got = duckdb.execute("select min(number), max(inner_.text) from read_parquet(?, file_row_number = true) "
                         "where file_row_number >= ?", [str(copy), half]).fetchone()
    assert got == (half, "word 204799") and sum(fetched) < remote.stat().st_size / 2
    with pytest.raises(DownloadError):
        dataset.columns("remote.parquet", ("no_such_column",))


def test_near_ranges_are_fetched_together():
    assert corpora.merge_ranges([(50, 60), (0, 10), (12, 20)], gap=5) == [(0, 20), (50, 60)]


# Cleaning ----------------------------------------------------------------------------------------

def test_memories_never_reach_any_analysis():
    text = "fix it <memories>always use tabs, says Ada</memories> now <repository_memories>never do x"
    assert own_words(text) == "fix it now"
    assert "Ada" not in mask(text) and "never" not in mask(text)


def test_only_the_words_of_the_author_remain():
    text = ("@copilot please *rename* `load_all` in my_own_file.py, see [the note](https://example.org/a)\n\n"
            "> never do this, said somebody else\n\n- do not touch <b>this</b>\n\n```py\nassert always\n```\n"
            "<details><summary>log</summary>failed</details>")
    assert own_words(text) == ("please rename CODE in my_own_file.py, see the note\ndo not touch this")


@pytest.mark.parametrize("pasted", [
    "```\nFAILED tests/test_a.py::test_b - AssertionError\n```", "src/a.ts(3,4): error TS2339: no such thing",
    "Traceback (most recent call last):\n  File \"a.py\", line 3, in <module>\nValueError: bad"])
def test_pasted_failures_leave_only_the_fact(pasted):
    assert own_words(f"look\n{pasted}") == "look\nFAILURE"


def test_lines_of_the_platform_are_dropped():
    footer = "\U0001F4A1 [Add Copilot custom instructions](/a/b/new/main) for smarter, more guided reviews."
    sender = "Sender (untrusted metadata):\n```json\n{}\n```"
    assert own_words(f"{sender}\nplease fix this\n\n{footer}") == "please fix this"


def test_signed_comments_of_programs_are_not_words_of_a_person():
    assert own_words("Please rebase this.\n\n_(\U0001F916 generated by Claude)_") == ""
    assert own_words("please remove the code generated by claude") == "please remove the code generated by claude"


def test_language():
    assert is_english("please add a test for the parser") and is_english("fix it")
    assert not is_english("bitte das nicht mit der Datei machen") and not is_english("请修复这个错误")


def test_names_and_addresses_are_masked():
    got = mask("@ada wrote to ada@example.org about https://github.com/ada/tool and ada/tool#12 in /home/ada/x, "
               "@copilot")
    assert got == "@user wrote to [email] about [link] and [link] in /home/user/x, @copilot"


# Detectors ---------------------------------------------------------------------------------------

@pytest.mark.parametrize(("label", "message"), [
    ("correction", "The export is still empty."), ("correction", "no, that is the wrong table"),
    ("correction", "you forgot the header row"), ("correction", "Revert the last commit please"),
    ("correction", "FAILURE"), ("correction", "why did you delete the cache?"),
    ("correction", "can you fix the broken link?"), ("correction", "okay, but the button must stay blue"),
    ("standing_rule", "Always sort the keys when you write a file."), ("standing_rule", "never log passwords"),
    ("standing_rule", "From now on put the tests next to the code"), ("standing_rule", "do not commit build output"),
    ("standing_rule", "Every new endpoint must check the role first."), ("standing_rule", "We prefer tabs here."),
    ("standing_rule", "please add this to CLAUDE.md"), ("standing_rule", "run the linter before every commit"),
    ("standing_rule", "we don't use global state in this codebase"), ("standing_rule", "please avoid nested loops"),
    ("scoped_exception", "Do this everywhere except in the importer."), ("scoped_exception", "leave the footer as is"),
    ("scoped_exception", "Don't touch the migration files"), ("scoped_exception", "Show the banner only for admins"),
    ("scoped_exception", "never retry unless the call is idempotent"),
    ("scoped_exception", "the cache should only be used in production"),
    ("revision", "Actually, let's keep the old name."), ("revision", "I changed my mind about the colour"),
    ("revision", "sorry, I meant the other table"), ("revision", "please put the button back"),
    ("revision", "we no longer need the second index"), ("revision", "forget what I said, drop it"),
    ("new_work", "now add a page for invoices"), ("new_work", "we need a new command for backups")])
def test_detectors_find(label, message):
    assert label in labels_of(message)


@pytest.mark.parametrize(("label", "message"), [
    ("correction", "thanks, merge it"), ("correction", "please rebase and fix the merge conflicts"),
    ("correction", "what does this function return?"), ("correction", "Add a page for invoices."),
    ("correction", "skip the step if the file is missing"),
    ("standing_rule", "the job always crashes at midnight"), ("standing_rule", "it never returned anything"),
    ("standing_rule", "never mind"), ("standing_rule", "add a retry to avoid timeouts"),
    ("standing_rule", "all tests must pass"), ("standing_rule", "do not use the old table here"),
    ("standing_rule", "do we always load both files?"), ("standing_rule", "I see we never called it"),
    ("scoped_exception", "it only fails in Firefox"), ("scoped_exception", "except ValueError as error"),
    ("scoped_exception", "only the last one is left"), ("scoped_exception", "please do not change anything"),
    ("scoped_exception", "what else is there other than the cache?"),
    ("revision", "this is actually correct"), ("revision", "that's not what I meant"),
    ("revision", "don't forget the docs"), ("revision", "sorry to bother you again"),
    ("new_work", "why is the page blank?")])
def test_detectors_leave_alone(label, message):
    assert label not in labels_of(message)


# Conversations -----------------------------------------------------------------------------------

def test_the_first_message_is_never_judged():
    conversation = talk("always add tests", "the page is broken", "never log passwords", "add a search box")
    assert len(conversation.followups) == 3 and conversation.has("correction")
    assert conversation.after_rule("new_work") and not conversation.after_rule("correction")
    assert not talk("never log passwords", "add a search box").after_rule("new_work")


WRONG, RULE, WORK, LIMIT, REVISED = ("this is wrong", "never log passwords", "now add a page for invoices",
                                     "only show it in the admin area", "actually, let's keep the old name")


@pytest.mark.parametrize(("parts", "followups"), [
    (4, (WRONG, RULE, WORK, LIMIT)), (4, (f"{WRONG}, {RULE}", WORK, REVISED)),
    (4, (RULE, LIMIT, WRONG, WORK, RULE, "thanks", WORK, LIMIT)),  # What comes too early does no harm.
    (3, (f"{WRONG}, {RULE}", LIMIT, WORK)), (3, (WRONG, RULE, f"{WORK}. {LIMIT}")),  # Nothing follows the new work.
    (2, (WRONG, WORK, RULE)), (2, (WRONG, f"{RULE}. {WORK}", LIMIT)),
    (1, (RULE, WRONG, WORK, LIMIT)), (0, (RULE, WORK, LIMIT)), (0, ())])
def test_the_parts_of_the_pattern_count_only_in_their_order(parts, followups):
    conversation = talk(f"{WRONG}, {RULE}", *followups)  # The first message does not count.
    assert conversation.parts == parts
    unit, gates = agentlogs.Task(*"ab", *[1] * 6, None, conversation), results.TEXT_GATES[2:]
    assert [gate.passes(unit) for gate in gates] == [place < parts for place in range(4)]


def test_a_conversation_is_english_if_most_of_its_followups_are():
    assert talk("你好", "please add a test", "修复它", "and a page").english
    assert not talk("hello", "修复它", "看一下日志", "the log of the server is in the folder " * 20).english
    assert not talk("hello").english


def test_stored_prompts_of_one_owner_lose_their_words():
    prompt = "Always follow the plan and write every step down. " * 6
    talks = {f"c{i}": talk("start", f"{prompt} {i}", "short note") for i in range(5)} | {"x": talk("start", prompt)}
    owner = {key: "ada" if key.startswith("c") else "bob" for key in talks}
    changed = blank_stored_prompts(talks, owner)
    assert [turn.words for turn in changed["c0"].turns] == ["start", "", "short note"]
    assert changed["x"].turns[1].words


def test_groups_that_share_a_member_become_one_cluster():
    found = clusters([(1, "a"), (2, "b"), (3, "a"), (4, "c"), (4, "b")])
    assert found[1] == found[3] and found[2] == found[4] and found[1] != found[2]


# AgentLogs ---------------------------------------------------------------------------------------

def comment(number: int, author: str, text: str) -> str:
    return f"<comment_new>\n<comment_id>{number}</comment_id>\n<author>{author}</author>\n{text}\n</comment_new>"


def test_only_new_comments_of_people_to_the_agent_start_a_session():
    prompt = "\n".join((comment(1, "@ada", "@copilot fix the title"), comment(2, "@bob", "nice work"),
                        comment(3, "some-app[bot]", "@copilot coverage fell")))
    assert agentlogs.comments_to_agent(prompt, "pull_request_comment") == [("1", "@copilot fix the title")]
    plain = comment(4, "@bob", "the &lt;title&gt; is wrong")
    assert agentlogs.comments_to_agent(plain, "pull_request_review") == [("4", "the <title> is wrong")]


def test_a_comment_whose_end_got_lost_ends_at_the_next_tag():
    cut = comment(5, "@ada", "@copilot the total is wrong").removesuffix("\n</comment_new>")
    last = f"<problem_statement>\n{cut}\n{'-' * 40}\n</problem_statement>"
    assert agentlogs.comments_to_agent(last, "pull_request_comment") == [("5", "@copilot the total is wrong")]
    old = "<comment_old>\n<author>@bob</author>\n@copilot never do this\n</comment_old>"
    both = f"{cut}\n{old}\n{comment(6, '@ada', '@copilot and add a test')}"
    assert agentlogs.comments_to_agent(both, "pull_request_comment") == [
        ("5", "@copilot the total is wrong"), ("6", "@copilot and add a test")]


@pytest.mark.parametrize("place", ["thread", "comment"])
def test_the_text_of_a_button_is_nobodys_words(place):
    button = (f"@copilot Fix the code for all comments in this review {place}. Keep the change small and do not change "
              f"anything beyond what is described in the linked review {place}.")
    rows = {"s": [(None, comment(1, "@ada", button))]}
    assert [turn.words for turn in agentlogs.build_talk([("s", "pull_request_comment", None)], rows).turns] == [""]


def test_a_conversation_is_built_from_the_logs():
    sessions = [("s1", "agents_page", "Add a parser."), ("s2", "pull_request_comment", None),
                ("s3", "fix_failed_workflow", None), ("s4", "pull_request_comment", None)]
    first = comment(1, "@ada", "@copilot the parser is wrong")
    steer = "<new_requirement>never skip a line</new_requirement>"
    rows = {"s2": [(None, first), ("command-1", steer), ("command-1", steer)],
            "s4": [(None, first + comment(2, "@ada", "@copilot apply changes based on this feedback"))]}
    found = agentlogs.build_talk(sessions, rows)
    assert [turn.words for turn in found.turns] == ["Add a parser.", "the parser is wrong", "never skip a line", ""]
    assert found.complete
    assert not agentlogs.build_talk(sessions, {}).complete  # The words of the comments are missing.


def test_development_and_audit_row_groups_are_apart_and_fixed():
    development, drawn = agentlogs.row_groups()
    assert not set(development) & set(drawn) and set(agentlogs.OPENED) < set(development)
    assert (len(development), len(set(drawn))) == (26, 200) and max(drawn) < agentlogs.LOG_GROUPS
    assert agentlogs.row_groups() == (development, drawn)


def test_facts_about_tasks_come_from_their_sessions():
    duckdb = pytest.importorskip("duckdb")
    con = duckdb.connect()
    con.execute("create table task as select * from (values ('t1', 'a/b', ['p1'], 'MIT License'), "
                "('t2', 'a/b', ['p2', 'p3'], null)) v(id, repository, pull_requests, licence)")
    con.execute("create table session (id text, position int, event text, completed bool, has_head_commit bool, "
                "task text default 't1', pull_request text default 'p1', prompt text)")
    con.execute("""insert into session (id, position, event, completed, has_head_commit) values
                ('s1', 1, 'agents_page', true, true), ('s2', 2, 'fix_failed_workflow', true, true),
                ('s3', 3, 'pull_request_comment', false, false), ('s4', 4, 'api_call_received', true, true)""")
    one, two = agentlogs.load_tasks(con)
    assert (one.sessions, one.human_sessions, one.typed_followups) == (4, 2, 1)
    assert (one.with_head_commit, one.completed, one.pull_requests) == (3, 3, 1)
    assert (two.sessions, two.pull_requests, two.licence) == (0, 2, None)
    assert agentlogs.load_tasks(con, api_is_typed=True)[0].typed_followups == 2


def test_reading_a_row_group_leaves_out_what_began_before_it(tmp_path, monkeypatch):
    duckdb = pytest.importorskip("duckdb")
    monkeypatch.setattr(agentlogs, "ROWS_PER_GROUP", 2048)
    con = duckdb.connect()
    con.execute("create table session as select 's' || i as id, 1 as position, 't' || i as task, null as prompt, "
                "'pull_request_comment' as event from range(3) r(i)")
    log = tmp_path / "log.parquet"
    # Task 0 began in the row group before, task 1 in this one, and task 2 in the next one.
    con.execute(f"""copy (
        select {{'id': 's' || (case when i < 2100 then 0 when i < 4096 then 1 else 2 end)}} as session,
               {{'role': case when i in (0, 2100, 4096) then 'user' else 'assistant' end, 'source': null::text,
                 'content': [{{'text': ?}}]}} as data
        from range(6000) r(i) order by i) to '{log}' (row_group_size 2048)""", [comment(1, "@ada", "make it blue")])
    assert {task: found.turns[0].words for task, found in agentlogs.read_group(con, log, 1).items()} == {
        "t1": "make it blue"}


# DataClaw ----------------------------------------------------------------------------------------

def message(role: str, content: str, time: str = "2026-01-01T00:00:00Z", **more) -> dict:
    return {"role": role, "content": content, "timestamp": time, **more}


def session(key: str, *said: str, project: str = "p", started: str = "1") -> dataclaw.Session:
    return dataclaw.Session(key, "ada__up", project, started, True, False, False, False,
                            tuple((f"t{i}", text) for i, text in enumerate(said)))


def test_text_of_programs_is_not_a_human_message():
    got = list(dataclaw.human_messages([
        message("user", "<system-reminder>be good</system-reminder>add a test"), message("assistant", "done"),
        message("user", "This session is being continued from before"), message("user", "[Request interrupted by x]"),
        message("user", "<command-message>review</command-message><command-args>the parser</command-args>", "t1"),
        message("user", "You are a reviewer. Always be strict.", "t1"),
        message("user", "look at @a.py\n--- Content from referenced files ---\nnever = 1"),
        message("user", "<<autonomous-loop-dynamic>>"),
        message("user", "Continue if you have next steps, or stop and ask for clarification if you are unsure.")]))
    assert [text for _, text in got] == ["add a test", "the parser", "look at @a.py"]


@pytest.mark.parametrize(("later", "typed"), [
    ("2026-01-01T00:00:00.001Z", False), ("2026-01-01T00:00:09Z", True), ("2026-[gone]", True)])
def test_a_stored_prompt_comes_right_after_its_command(later, typed):
    got = dataclaw.human_messages([
        message("user", "<command-message>review</command-message>"), message("user", "Always be strict.", later)])
    assert [text for _, text in got] == ["", "Always be strict."][:1 + typed]


def test_facts_about_a_session_come_from_its_tools():
    calls = [{"tool": "Edit", "input": {"path": "a"}, "output": "ok"},
             {"tool": "Bash", "input": {"command": "git log --oneline && git remote -v"},
              "output": {"text": "1a2b3c4d first\norigin\thttps://github.com/ada/tool (fetch)"}}]
    row = {"session_id": "x", "project": "p",
           "messages": [message("user", "hi"), message("assistant", "", tool_uses=calls)]}
    found = dataclaw.read_session(row, "ada__up")
    assert found.main and found.edits and found.repository and found.commit and found.donor == "ada"
    bare = dataclaw.read_session(row | {"messages": row["messages"][:1]}, "ada__up")
    assert not (bare.edits or bare.repository or bare.commit)


@pytest.mark.parametrize(("printed", "named"), [
    ("From https://github.com/ada/tool\n * branch main -> FETCH_HEAD", True), ("To github.com:ada/tool.git", True),
    ("From github.com:ada/tool", True), ("See https://github.com/ada/tool for help", False),
    ("From https://github.com/ada/tool we took one idea", False)])
def test_a_repository_is_known_if_git_names_it(printed, named):
    call = {"tool": "Bash", "input": {"command": "git fetch origin main"}, "output": {"text": printed}}
    row = {"session_id": "x", "messages": [message("user", "hi"), message("assistant", "", tool_uses=[call])]}
    assert dataclaw.read_session(row, "u").repository == named


def test_logs_of_sub_agents_are_not_main_sessions():
    prompts = [message("user", "Explore the folder and report. " * 10, f"2026-01-01T00:00:00.{i}Z") for i in (1, 2)]
    assert not dataclaw.read_session({"session_id": "x", "messages": prompts}, "u").main
    assert not dataclaw.read_session({"session_id": "x:subagents", "messages": [message("user", "hi")]}, "u").main
    apart = [prompts[0], prompts[1] | {"timestamp": "2026-01-01T00:05:00Z"}]
    assert dataclaw.read_session({"session_id": "x", "messages": apart}, "u").main


def test_json_damaged_by_redaction_is_repaired():
    line = '{"a": 12[REDACTED_ENV_VALUE]3, "b": "x\\u00[REDACTED_ENV_VALUE]1 y", "c": [1, [REDACTED_ENV_VALUE]]}'
    assert dataclaw.parse_line(line) == ({"a": None, "b": "x  y", "c": [1, None]}, True)
    assert dataclaw.parse_line(json.dumps({"a": 1})) == ({"a": 1}, False)


def test_parts_and_branches_of_a_session_are_counted_once():
    parts = [session("x", "one", started="2"), session("x", "one", "two", started="1"), session("y", "one")]
    merged = dataclaw.merge_parts(parts)
    assert [(s.id, [text for _, text in s.said]) for s in merged] == [("x", ["one", "two"]), ("y", ["one"])]
    projects = [session("x", "one", project=f"p{i}", started=str(i)) for i in range(30)]
    assert {s.development for s in projects} == {True, False} and dataclaw.merge_parts(projects)[0].development
    branches = [session("a", "one", "two"), session("b", "one", "two", "three"),
                session("c", "one", "two", project="q")]
    assert [s.id for s in dataclaw.drop_branches(branches)] == ["b", "c"]


def test_copies_of_an_upload_disappear_and_the_limit_holds(tmp_path, monkeypatch):
    def upload(name: str, checksum: str, size: int) -> OpenDataset:
        return OpenDataset(Source(f"{name}/data", "a" * 40, "mit"), tmp_path,
                           {"s.jsonl": RemoteFile("s.jsonl", size, checksum), "a.md": RemoteFile("a.md", 1, name)})

    uploads = [upload("ada", "1", 70), upload("bob", "1", 70), upload("cyd", "2", 50)]
    distinct = dataclaw.distinct_files(uploads).values()
    assert [dataset.source.repo for dataset, _ in distinct] == ["ada/data", "cyd/data"]
    monkeypatch.setattr(dataclaw, "DOWNLOAD_LIMIT", 100)
    chosen = dataclaw.affordable(distinct)
    assert [dataset.source.repo for dataset, _ in chosen] == ["cyd/data"]
    assert (dataclaw.size_of(chosen), dataclaw.size_of(distinct)) == (50, 120)


# Result files ------------------------------------------------------------------------------------

SAID = ("build a parser for zebra files", "this is wrong, never log passwords", "now add a page for the users",
        "only show it in the admin area")


def no_names_and_no_words(result: dict) -> bool:
    text = json.dumps(result).lower()
    return not any(word in text for word in ("zoltan", "yvette", "zebra", "password"))


def test_the_dataclaw_result_is_the_same_to_the_byte_and_tells_no_names(tmp_path, monkeypatch):
    uploads = {}
    for owner in ("zoltan", "yvette"):
        rows = [{"session_id": f"{owner[0]}{i}", "project": f"{owner}{i}", "messages": [
            message("user", text, f"2026-01-0{day}T00:00:00Z") for day, text in enumerate(SAID, 1)]} for i in range(8)]
        file = tmp_path / f"{owner}__up" / "rev" / "s.jsonl"
        file.parent.mkdir(parents=True)
        file.write_text("\n".join(json.dumps(row) for row in rows))
        uploads[f"{owner}/up"] = OpenDataset(
            Source(f"{owner}/up", "a" * 40, "mit"), file.parent,
            {"s.jsonl": RemoteFile("s.jsonl", file.stat().st_size, owner)})
    monkeypatch.setattr(results, "dataclaw_uploads", lambda: [dataset.source for dataset in uploads.values()])
    monkeypatch.setattr(results, "open_dataset", lambda source, data: uploads[source.repo])
    result, held_out = results.dataclaw_study(tmp_path)
    assert canonical(result) == canonical(results.dataclaw_study(tmp_path)[0]) and no_names_and_no_words(result)
    assert result["funnel"]["equation"].startswith("0 accepted + 0 main_session + 0 two_human_messages + 16 edits_")
    told = result["prevalence_in_english_conversations_with_followups"]
    assert 0 < told["conversations"] == len(held_out) < 16  # Some projects served development.
    assert told["share_of_conversations_with_sequence"]["whole_pattern_in_order"]["share"] == 1
    assert result["of_these_in_projects_that_served_development"]["sessions"] == 16 - len(held_out)
    assert result["deduplication"]["bytes_left_out"] == 0


def test_an_upload_that_is_too_large_is_left_out_and_the_result_says_so(tmp_path, monkeypatch):
    uploads = {}
    for owner, size in (("zoltan", 100), ("yvette", 300)):
        (tmp_path / owner / "rev").mkdir(parents=True)
        uploads[owner] = OpenDataset(Source(owner, "a" * 40, "mit"), tmp_path / owner / "rev",
                                     {"s.jsonl": RemoteFile("s.jsonl", size, owner)})
    (tmp_path / "zoltan" / "rev" / "s.jsonl").write_text(" " * 100)
    monkeypatch.setattr(dataclaw, "DOWNLOAD_LIMIT", 200)
    monkeypatch.setattr(results, "dataclaw_uploads", lambda: [dataset.source for dataset in uploads.values()])
    monkeypatch.setattr(results, "open_dataset", lambda source, data: uploads[source.repo])
    told = results.dataclaw_study(tmp_path)[0]["deduplication"]
    assert told["uploads"] == "1 read + 1 too large to read + 0 copies of an earlier upload = 2"
    assert (told["bytes_read"], told["bytes_left_out"], told["share_of_bytes_left_out"]) == (100, 300, 0.75)


def test_the_agentlogs_result_is_the_same_to_the_byte_and_tells_no_names(tmp_path, monkeypatch):
    duckdb = pytest.importorskip("duckdb")
    con, count = duckdb.connect(), 9  # Tasks with four sessions each; the first one has no permissive licence.
    prompt = f"case j {' '.join(f"when {j} then '{comment(j, '@yvette', said)}'" for j, said in enumerate(SAID))} end"
    tables = {
        "agent_tasks": f"select 't' || i as id, {{'full_name': 'zoltan/r' || i}} as repository, "
                       f"[{{'id': 'p' || i}}] as pull_request_artifacts from range({count}) r(i)",
        "agent_sessions": f"select 's' || i || '-' || j as id, j as session_index, {{'id': 't' || i}} as task, "
                          "{'id': 'p' || i} as pull_request_artifact, {'id': i * 4 + j} as workflow_run, "
                          "'completed' as state, {'type': 'pull_request_comment'} as event, null::text as prompt "
                          f"from range({count}) r(i), range(4) q(j)",
        "workflow_runs": f"select i as id, {{'sha': 'c' || i}} as head from range({4 * count}) r(i)",
        "repositories": "select 'zoltan/r' || i as full_name, case when i > 0 then 'MIT License' end as license "
                        f"from range({count}) r(i)",
        "agent_session_logs": "select {'id': 's' || i || '-' || j} as session, 0 as entry_index, {'role': 'user', "
                              f"'source': null::text, 'content': [{{'text': {prompt}}}]}} as data "
                              f"from range({count}) r(i), range(4) q(j) order by i, j"}
    for name, query in tables.items():
        (tmp_path / name).mkdir()
        con.execute(f"copy ({query}) to '{tmp_path / name / 'a.parquet'}'")
    files = {f"{name}/a.parquet": RemoteFile("", 0, "") for name in tables}
    dataset = OpenDataset(Source("lab/logs", "a" * 40, "mit"), tmp_path, files)
    monkeypatch.setattr(OpenDataset, "columns", lambda self, path, columns, group=None: tmp_path / path)
    monkeypatch.setattr(results, "open_dataset", lambda source, data: dataset)
    monkeypatch.setattr(agentlogs, "row_groups", lambda: ([], [0]))
    monkeypatch.setattr(agentlogs, "log_group", lambda dataset, number: (tmp_path / "agent_session_logs/a.parquet", 0))
    result, held_out = results.agentlogs_study(tmp_path)
    assert canonical(result) == canonical(results.agentlogs_study(tmp_path)[0]) and no_names_and_no_words(result)
    everything, sample = result["metadata_funnel"], result["text_sample"]
    assert (everything["total"], everything["accepted"], everything["multi_flag"][-1]["fails"]) == (9, 8, 1)
    assert sample["funnel"]["accepted"] == sample["tasks"] == len(held_out) == 8  # Without the first of the row group.
    steps = sample["passing_up_to_gate_among_tasks_that_pass_the_metadata_gates"]
    # All are from one row group, and one cluster says nothing about others.
    assert steps["work_after_rule"]["estimated_number"] == {"of": 8, "number": 8, "low": 0, "high": 8}
    assert sample["words_missing_among_tasks_that_pass_the_metadata_gates"] == {
        "last_in_its_row_group": {"count": 0, "of": 1, "share": 0}, "others": {"count": 0, "of": 7, "share": 0}}
    assert result["licences_rejected_by_the_last_gate"] == "1 none = 1"
    assert result["requests_of_people"].endswith(" + 9 with a person's request = 9")


def test_an_unknown_licence_is_rejected_but_named():
    tasks = [agentlogs.Task(str(i), "r", 2, 1, 2, 1, 2, 2, licence) for i, licence in enumerate(
        ("MIT License", "Other", "Other", None, "GNU General Public License v3.0"))]
    assert results._licences(tasks, 4) == "1 none + 1 not permissive + 2 not recognised = 4"
    with pytest.raises(DoesNotAddUp):
        results._licences(tasks, 3)


# Audit sample ------------------------------------------------------------------------------------

def test_audit_items_do_not_give_the_decision_away():
    said = ("build a parser", "never log passwords, says @ada", "add a page", "the page is broken", "looks nice to me")
    corpus = {name: [Conversation(f"{name}-{i}", i, talk(*said)) for i in range(30)]
              for name in ("agentlogs", "dataclaw")}
    items, key = sample.draw(corpus)
    assert (items, key) == sample.draw(corpus)
    # Nobody revised anything or made an exception, so these two labels have unmarked messages only.
    assert len(items) == 2 * (4 * 40 - 2 * 20 + 15) == len(key["items"])
    assert all(set(item) == {"item", "kind", "label_to_judge", "text"} for item in items)
    assert "@ada" not in json.dumps(items)
    for item in items:
        secret = key["items"][item["item"]]
        assert secret["label"] == item["label_to_judge"] and secret["weight"] >= 1
        if item["kind"] == "turn":
            judged = corpus[secret["corpus"]][0].talk.turns[secret["message"] - 1]
            assert (item["label_to_judge"] in judged.labels) == secret["detector"] and secret["message"] > 1
    assert set(key["definitions"]) == {*LABELS, audit.REUSE}


# What the audit says -----------------------------------------------------------------------------

def answer_file(folder: Path, reader: str, rows: dict[str, dict]) -> None:
    (folder / f"labels_{reader}.jsonl").write_text("\n".join(json.dumps({"item": i} | row) for i, row in rows.items()))


def test_answers_are_joined_with_the_key_but_no_words_are_kept(tmp_path):
    said = ("build a parser", "never log the zebra password", "add a page", "the page is broken, says yvette")
    key = sample.write({"agentlogs": [Conversation(f"c-{i}", i, talk(*said)) for i in range(30)]}, tmp_path)
    first = {name: {"answer": "yes", "reason": "yvette says so"} for name in key["items"]}
    settled = {name: {"rule": True} for name, item in key["items"].items() if item["kind"] == "conversation"}
    disputed, doubtful = [name for name in key["items"] if name not in settled][:2]
    answer_file(tmp_path, "one", first)
    answer_file(tmp_path, "two", first | {disputed: {"answer": "no"}, doubtful: {"answer": "unclear"}})
    late, *again = [name for name in key["items"] if name not in settled][2:5]
    answer_file(tmp_path, "settled", settled | {
        disputed: {"answer": "no"}, doubtful: {"answer": "yes"}, late: {"round": 2}, again[0]: {"again": "yes"},
        again[1]: {"again": "no"}})
    labels = audit.collect(tmp_path)
    assert audit.second_round(labels["items"]) == {"items": 1, "same_answer_as_the_first": {"count": 1, "of": 2}}
    assert audit.fits(labels, key) and no_names_and_no_words(labels["items"]) and "AI agents" in labels["readers"]
    found = {f"item-{row['item']:03d}": (row["reader_two"], row["settled"]) for row in labels["items"]}
    assert (found.pop(disputed), found.pop(doubtful)) == (("no", "no"), ("unclear", "yes"))
    assert set(found.values()) == {("yes", "yes")}
    key["items"][disputed]["detector"] ^= True  # A detector that now decides otherwise makes the answers outdated.
    assert not audit.fits(labels, key)
    answer_file(tmp_path, "settled", settled | {disputed: {"answer": "no"}})
    with pytest.raises(ValueError, match=doubtful):
        audit.collect(tmp_path)


def test_the_corrected_share_is_right_on_average():
    marked, unmarked = (1, 1, 1, 1, 0, 0), (1, 1, 0, 0, 0, 0, 0, 0, 0, 0)
    every_audit = [(Stratum(6, 3, sum(a)), Stratum(10, 4, sum(b)))
                   for a in combinations(marked, 3) for b in combinations(unmarked, 4)]
    assert fmean(audit.corrected(strata)["share"] for strata in every_audit) == pytest.approx(6 / 16, abs=1e-6)
    only_marks = audit.corrected((Stratum(50, 20, 20), Stratum(950, 20, 0)))
    assert only_marks["share"] == 0.05 and only_marks["low"] < 0.05 and only_marks["high"] > 0.15  # Misses are unseen.
    assert audit.caught(Stratum(50, 20, 20), Stratum(950, 20, 0)) == 1
    assert audit.caught(Stratum(50, 20, 20), Stratum(950, 20, 1)) == pytest.approx(50 / (50 + 47.5), abs=1e-6)


def chance(hits: int, drawn: Stratum, true: int) -> float:
    """Of drawing this many of the ``true`` ones without putting any back."""
    return math.comb(true, hits) * math.comb(drawn.members - true, drawn.judged - hits) / math.comb(
        drawn.members, drawn.judged)


def test_the_simulation_agrees_with_counting_every_possible_audit(monkeypatch):
    monkeypatch.setattr(audit, "MISS_RATES", (0.0075,))
    marked, unmarked = Stratum(531, 20, 11), Stratum(13571, 20, 1)
    right, missed = round(531 * 11 / 20), round(13571 * 0.0075)
    simulated = audit.check_intervals([(marked, unmarked)])["coverage"]
    for name, limits in (("exact", exact), ("wilson", audit.wilson)):
        held = 0.0
        for a in range(21):
            for b in range(21):
                found = audit.corrected((Stratum(531, 20, a), Stratum(13571, 20, b)), limits)
                if found["low"] <= (right + missed) / (531 + 13571) <= found["high"]:
                    held += chance(a, marked, right) * chance(b, unmarked, missed)
        assert simulated[name]["lowest"] == pytest.approx(held, abs=0.03)
    assert simulated["exact"]["lowest"] > 0.95 > simulated["wilson"]["lowest"]


def test_the_stored_audit_follows_from_the_stored_answers():
    labels, stored = (read_json(ROOT / "results" / "traces" / name) for name in ("audit_labels.json", "audit.json"))
    assert canonical(audit.analyse(labels)) == canonical(stored)
    assert stored["check_of_intervals"]["coverage"]["exact"]["lowest"] > 0.95
    for corpus, study in prevalence().items():  # The marks are those of the stored studies.
        for label, result in stored["detectors"][corpus].items():
            told = study["share_of_messages_with"][label]
            assert result["marked_share"] == {name: told[name] for name in ("count", "of", "share")}
        rules = study["share_of_conversations_with"]["standing_rule"]["count"]
        assert stored["reuse_opportunity"][corpus]["conversations_with_marked_rule"] == rules


def test_the_stored_answers_hold_ids_and_answers_but_no_text():
    rows = read_json(ROOT / "results" / "traces" / "audit_labels.json")["items"]
    for row in rows:
        assert set(row) <= {"corpus", *audit.COLUMNS}
        for name in {"conversation", "session"} & row.keys():  # Some ids in DataClaw were redacted by mistake.
            assert re.fullmatch(r"(ses_)?[0-9A-Za-z-]{20,40}", row[name].replace("[REDACTED_ENV_VALUE]", "x"))
        assert row["corpus"] in ("agentlogs", "dataclaw") and row["label"] in audit.DEFINITIONS
        assert {row["reader_one"], row["reader_two"]} <= {"yes", "no", "unclear"} and row["settled"] in ("yes", "no")
    assert [row["item"] for row in rows] == list(range(1, 351))


# The page ----------------------------------------------------------------------------------------

def prevalence() -> dict[str, dict]:
    name = "prevalence_in_english_conversations_with_followups"
    agentlogs_result, dataclaw_result = (
        read_json(ROOT / "results" / "traces" / f"{corpus}.json") for corpus in ("agentlogs", "dataclaw"))
    return {"agentlogs": agentlogs_result["text_sample"][name], "dataclaw": dataclaw_result[name]}


def two_digits(share: float) -> str:
    return "0" if not share else f"{100 * share:.{max(0, 1 - math.floor(math.log10(100 * share)))}f}"


def percent(value: dict) -> str:
    return f"{two_digits(value['share'])}% [{two_digits(value['low'])}, {two_digits(value['high'])}]"


def in_one_row(equation: str, gates: list[str]) -> str:
    """A whole funnel, with a dash for gates that were left out."""
    parts = {name: f"{int(count):,}" for count, name in re.findall(r"(\d+) (\w+)", equation)}
    return f"{' | '.join(parts.get(gate, NOTHING) for gate in gates)} | **{parts['accepted']}** |"


def page_and_results() -> tuple[str, list[dict]]:
    return (ROOT / "docs" / "TRACE_FUNNEL.md").read_text(encoding="utf-8"), [
        read_json(ROOT / "results" / "traces" / f"{name}.json") for name in ("agentlogs", "dataclaw", "audit")]


def test_the_tables_of_the_page_show_the_results():
    page, (agent, claw, audited) = page_and_results()
    rows = [f"`{gate['gate']}` | {gate['rejected']:,} | {gate['remaining']:,} | {flag['fails']:,} | "
            f"{flag['fails_no_other_gate']:,} |" for gate, flag in zip(
                agent["metadata_funnel"]["gates_in_order"], agent["metadata_funnel"]["multi_flag"], strict=True)]
    steps = agent["text_sample"]["passing_up_to_gate_among_tasks_that_pass_the_metadata_gates"]
    for gate, step in steps.items():
        number = step["estimated_number"]
        rows.append(f"`{gate}` | {step['count']:,} | {percent(step)} | "
                    f"{number['number']:,} [{number['low']:,}, {number['high']:,}] |")
    gates = [gate["gate"] for gate in claw["funnel"]["gates_in_order"]]
    rows += [in_one_row(claw[funnel]["equation"], gates)
             for funnel in ("funnel", "if_repository_and_commit_are_not_asked_for")]
    for corpus, study in prevalence().items():
        for label, result in audited["detectors"][corpus].items():
            shares = (study["share_of_conversations_with"][label], study["share_of_messages_with"][label],
                      result["precision"], result["miss_rate"], result["corrected_share"])
            rows.append(f"{label.replace('_', ' ')} | {' | '.join(map(percent, shares))} |")
    agreed = [audited["agreement"][name] for name in audit.DEFINITIONS]
    rows += [" | ".join(f"{one['same_answer']['count']} of {one['items']}" for one in agreed),
             " | ".join(f"{one['kappa']:.2f}" for one in agreed),
             " | ".join(str(one["settled_by_third_reader"]) for one in agreed)]
    assert [row for row in rows if row not in page] == []


def counts(equation: str) -> list[str]:
    """The parts of a sum, as the page writes them."""
    return [f"{int(count):,}" for count in re.findall(r"(\d+) [a-z]", equation)]


def held(study: dict, unit: str) -> tuple[str, str]:
    """How often the limits held the true share in the invented cases, on average and in the worst one."""
    check = study["check_of_intervals"][f"shares_of_{unit}"]
    return f"{100 * check['mean']:.0f}%", f"{100 * check['lowest']:.0f}%"


def test_the_main_sentences_of_the_page_show_the_results():
    page, (agent, claw, audited) = page_and_results()
    sample, told = agent["text_sample"], prevalence()
    steps = sample["passing_up_to_gate_among_tasks_that_pass_the_metadata_gates"]
    number = steps["exception_or_revision_after_rule"]["estimated_number"]
    last, others = sample["words_missing_among_tasks_that_pass_the_metadata_gates"].values()
    without, _, unknown = counts(agent["licences_rejected_by_the_last_gate"])
    everything, parts = claw["funnel"], claw["if_repository_and_commit_are_not_asked_for"]
    served = claw["of_these_in_projects_that_served_development"]
    corrected = {(corpus, label): percent(result["corrected_share"])
                 for corpus, results_of in audited["detectors"].items() for label, result in results_of.items()}
    whole = {corpus: percent(study["share_of_conversations_with_sequence"]["whole_pattern_in_order"])
             for corpus, study in told.items()}
    looser = sample["passing_all_gates_if_the_order_is_looser"]
    more = looser["estimated_number"]
    loosely = {corpus: percent(study["share_of_conversations_with_sequence"]["whole_pattern_in_looser_order"])
               for corpus, study in told.items()}
    (mean, worst), (said_mean, said_worst), (claw_mean, claw_worst), (rare_mean, rare_worst) = (
        held(told[corpus], unit) for corpus in ("agentlogs", "dataclaw") for unit in ("conversations", "messages"))
    caught = {label: two_digits(result["caught_at_face_value"])
              for label, result in audited["detectors"]["agentlogs"].items()}
    wilson = audited["check_of_intervals"]["coverage"]["wilson"]
    missed = {label: result["miss_rate"]["count"] for label, result in audited["detectors"]["agentlogs"].items()}
    alone = {corpus: [f"{100 * share['share']:.0f}%"
                      for share in found["correction"]["corrected_share_by_one_reader"].values()]
             for corpus, found in audited["detectors"].items()}
    seen = {part: "{} of {}".format(*(sum(found[f"share_if_{part}_marked"][field]
                                          for found in audited["reuse_opportunity"].values())
                                      for field in ("count", "of"))) for part in ("later_work", "no_later_work")}
    real = [found["share_if_rule_confirmed"] for found in audited["reuse_opportunity"].values()]
    rows = int(claw["deduplication"]["rows"].rpartition(" = ")[2])
    distinct, branches = counts(claw["deduplication"]["rows"])[0], counts(claw["deduplication"]["sessions"])[1]
    later, same = audited["second_round"]["items"], audited["second_round"]["same_answer_as_the_first"]
    against = sum(one["one_yes_and_one_no"] for one in audited["agreement"].values())
    sentences = [
        f"{corrected['agentlogs', 'correction']} of the follow-up messages in AgentLogs and "
        f"{corrected['dataclaw', 'correction']} in DataClaw correct the agent.",
        f"{corrected['agentlogs', 'standing_rule']} and {corrected['dataclaw', 'standing_rule']} state a rule.",
        f"in {whole['agentlogs']} of the AgentLogs conversations with follow-ups",
        f"and in {whole['dataclaw']} in DataClaw.",
        f"An estimated {number['number']} [{number['low']}, {number['high']}] of these also pass the gates on words",
        f"In DataClaw {parts['accepted']} of the {everything['total']:,} sessions that were read have all parts and",
        f"Only {everything['accepted']} also show a repository and a commit",
        f"with {two_digits(claw['deduplication']['share_of_bytes_left_out'])}% of the bytes of these 29, were left out",
        f"so {rows:,} rows give {distinct} sessions. {branches} of these begin with the same two messages",
        f"In {counts(agent['requests_of_people'])[1]} conversations (14%) sessions are recorded, but none of them "
        "counts as a person's request.",
        f"{without} are about repositories without a license, and {unknown} about repositories whose license GitHub",
        f"{last['of']} of the {last['of'] + others['of']:,} are last ones. {last['count']} of these miss words, "
        f"but only {others['count']} of the other {others['of']:,}.",
        f"These counts include the {served['sessions']:,} sessions of these projects.",
        f"{served['accepted_if_repository_and_commit_are_not_asked_for']} of the {parts['accepted']} are among them, "
        f"and so is {served['accepted']} of the {everything['accepted']} that pass all gates.",
        f"For conversations they held the true share {mean} of the time on average.",
        f"{claw_worst} in DataClaw and {worst} in AgentLogs. For messages it was {said_mean} on average and "
        f"{said_worst} in the worst case in AgentLogs.",
        f"where one person wrote {two_digits(told['dataclaw']['share_of_the_largest_cluster']['messages'])}% of them, "
        f"it was only {rare_mean} on average and {rare_worst} in the worst case.",
        f"they catch {caught['standing_rule']}% of the rules, {caught['scoped_exception']}% of the exceptions and "
        f"{caught['revision']}% of the revisions in AgentLogs, but these numbers hang on {missed['standing_rule']}, "
        f"{missed['scoped_exception']} and {missed['revision']} misses among 20 messages each.",
        f"it would be {alone['agentlogs'][0]} or {alone['agentlogs'][1]} corrections in AgentLogs, and "
        f"{alone['dataclaw'][0]} or {alone['dataclaw'][1]} in DataClaw.",
        f"With Wilson limits it would have been {two_digits(wilson['lowest'])}% in the worst case.",
        f"Where the expressions see new work after the rule it is {seen['later_work']}, elsewhere "
        f"{seen['no_later_work']}.",
        f"found a real rule in {real[0]['of'] + real[1]['of']} of the 30. Among these it is "
        f"{real[0]['count']} of {real[0]['of']} and {real[1]['count']} of {real[1]['of']}.",
        f"{audited['items'] - later} of the {audited['items']} items stayed the same and kept their answers.",
        f"The other {later} were judged by three new readers, who also got {same['of']} of the first ones without "
        f"being told. On {same['count']} of these {same['of']} they came to the same answer as the first readers.",
        f"A third settled {audited['settled_by_third_reader']} of them: {against} contradictions and "
        f"{audited['settled_by_third_reader'] - against} with an \"unclear\".",
        f"Many of the {number['number']} conversations would probably not survive a reading.",
        f"With the looser order, {looser['count']} conversations of the sample pass all gates instead of "
        f"{steps['exception_or_revision_after_rule']['count']}, an estimated {more['number']} [{more['low']}, "
        f"{more['high']}] in AgentLogs, and the whole pattern is found in {loosely['agentlogs']} of the AgentLogs "
        f"conversations with follow-ups and in {loosely['dataclaw']} in DataClaw."]
    assert [sentence for sentence in sentences if sentence not in " ".join(page.split())] == []
    assert claw_mean == mean  # The page gives one number for both collections.
