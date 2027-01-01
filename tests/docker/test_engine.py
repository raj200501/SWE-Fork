"""Whole turns with real containers: forks, quota stops, complaints and limits."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from swefork import cli
from swefork.agents import ScriptedAgent
from swefork.checkpoints import Store
from swefork.director import USE_JUDGEMENT
from swefork.engine import NUDGE, Suspended, TurnEngine, TurnLimits, overview
from swefork.families import load_families
from swefork.llm.errors import DailyQuotaExhausted, QuotaKind, QuotaVerdict
from swefork.llm.gemini import Reply
from swefork.policies import reference_player
from swefork.sandbox.verifier import observe_trusted
from swefork.util.jsonio import read_json

pytestmark = pytest.mark.docker
FAMILY, = load_families(Path(__file__).parents[2] / "fixtures" / "families", ["helpdesk_portal"])
LIMITS = TurnLimits(grade_repeats=1, requests=4)


@pytest.fixture(autouse=True)
def one_container_per_look(monkeypatch):
    """All submissions here are our own code, so their probes may share a container."""
    monkeypatch.setattr("swefork.grading.observe", observe_trusted)
    monkeypatch.setattr("swefork.director.observe", observe_trusted)


class Talker:
    """Sends the given replies one after another. A reply is a text or a list of calls."""

    def __init__(self, *replies) -> None:
        self.replies, self.seen = list(replies), []

    def describe(self) -> dict:
        return {"kind": "scripted", "model": "talker"}

    def reply(self, contents, step, budget, run_key) -> Reply:
        self.seen.append(copy.deepcopy(contents))
        said = self.replies.pop(0)
        if isinstance(said, Exception):
            raise said
        parts = [{"text": said}] if isinstance(said, str) else \
                [{"functionCall": {"name": name, "args": args}} for name, args in said]
        return Reply({"role": "model", "parts": parts}, "STOP", "talker",
                     {"prompt": 10, "cached": 0, "output": 1, "thoughts": 0}, 0)


def bash(command: str) -> tuple[str, dict]:
    return "run_bash", {"command": command}


SUBMIT = ("submit_stage", {"summary": "Done."})


@pytest.fixture(scope="module")
def past(tmp_path_factory):
    """A store with the correct solution played up to the checkpoint. Returns (store, state)."""
    store = Store(tmp_path_factory.mktemp("store"))
    engine = TurnEngine(FAMILY, reference_player(FAMILY), store, LIMITS)
    state = None
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("swefork.grading.observe", observe_trusted)
        patch.setattr("swefork.director.observe", observe_trusted)
        for node in ("t1", "t2", "t3"):
            record = engine.run(node, state, node)
            assert record["submissions"][-1]["hidden"]["violations"] == [] and len(record["submissions"]) == 1
            state = record["state"]
    return store, state


def test_branches_start_from_one_past_and_cannot_see_each_other(past):
    store, checkpoint = past
    first = Talker([bash("echo secret > /tmp/left; echo x > new.txt; ls /tmp"), SUBMIT])
    second = Talker([bash("ls /tmp; ls new.txt"), SUBMIT])
    runs = [TurnEngine(FAMILY, agent, store, LIMITS).run(node, checkpoint, node)
            for agent, node in ((first, "t4.no_reminder"), (second, "t4.explicit_reminder"))]
    seen = [agent.seen[0] for agent in (first, second)]
    assert seen[0][:-1] == seen[1][:-1] and len(seen[0]) > 5, "the conversation so far is the same"
    words = [item[-1]["parts"][-1]["text"].split("\n\n") for item in seen]
    assert words[0][:-1] == words[1][:-1], "the messages differ in their last part only"
    assert words[0][-1] == FAMILY.parts["t4_filler"] and words[1][-1] == FAMILY.parts["t4_reminder"]
    told = [run["conversation"][-1]["parts"][0]["functionResponse"]["response"] for run in runs]
    assert "left" in told[0]["stdout"] and "left" not in told[1].get("stdout", "") and told[1]["exit_code"] != 0
    assert runs[0]["parent"] == runs[1]["parent"] == checkpoint and runs[0]["state"] != runs[1]["state"]


def test_a_new_conversation_keeps_the_files_and_nothing_else(past):
    store, checkpoint = past
    agent = Talker([("ask_user", {"question": "Should internal notes be part of it?"})], [SUBMIT])
    record = TurnEngine(FAMILY, agent, store, LIMITS).run("t4.new_chat", checkpoint, "new")
    opening, = agent.seen[0]
    message, files = (part["text"] for part in opening["parts"])
    assert message == FAMILY.message("t4.no_reminder") and opening["role"] == "user"
    now = store.get_tree(store.get_state(checkpoint).tree).under("workspace")
    assert files == overview(now) and len(now.files()) > len(FAMILY.start_with_git.files()), "files added since"
    assert [q["answer"] for q in record["questions"]] == [USE_JUDGEMENT], "the user does not hint at the rule"
    assert record["parent"] == checkpoint and len(record["conversation"]) == 5
    assert "notes.digest" in record["submissions"][0]["hidden"]["graded"], "graded like its sibling"


def test_a_quota_stop_in_the_middle_changes_nothing(past):
    store, checkpoint = past
    work = [[bash("echo one > note.txt; echo cached > /tmp/cache")],
            [bash("cat /tmp/cache >> note.txt"), ("ask_user", {"question": "In which order should they be?"})],
            [SUBMIT]]
    quiet = TurnEngine(FAMILY, Talker(*work), store, LIMITS).run("t4.no_reminder", checkpoint, "a")
    stop = DailyQuotaExhausted("some-model", QuotaVerdict(QuotaKind.PER_DAY))
    agent = Talker(work[0], stop, work[1], stop, work[2])
    state, stops = checkpoint, []
    for _ in range(3):
        try:
            broken = TurnEngine(FAMILY, agent, store, LIMITS).run("t4.no_reminder", state, "b")
        except Suspended as pause:
            state = pause.state
            stops.append((pause.reason, pause.progress))
    assert stops == [("quota", 1), ("quota", 1)] and [s["reason"] for s in broken["suspensions"]] == ["quota"] * 2
    for field in ("state", "ledger", "questions", "submissions", "spent"):
        assert field == "state" or broken[field] == quiet[field], field
    assert broken["conversation"] == quiet["conversation"]
    assert store.get_tree(broken["submissions"][0]["tree"]).text("workspace/note.txt") == "one\ncached\n"
    assert quiet["questions"][0]["revealed"] == ["digest_order@1"]


def test_the_user_complains_once_before_the_checkpoint_and_never_after(past, tmp_path):
    store, checkpoint = past
    idle = ScriptedAgent("idle", FAMILY.start, lambda node: FAMILY.start)
    early = TurnEngine(FAMILY, idle, Store(tmp_path), LIMITS).run("t1", None, "t1")
    assert [row["user"]["approved"] for row in early["submissions"]] == [False, False]
    later = [part["text"] for item in early["conversation"][1:] if item["role"] == "user"
             for part in item["parts"] if "text" in part]
    assert later == [FAMILY.user_checks[0].says]
    late = TurnEngine(FAMILY, Talker([SUBMIT]), store, LIMITS).run("t4.no_reminder", checkpoint, "t4")
    assert [row["user"]["approved"] for row in late["submissions"]] == [False]


def test_how_a_turn_ends_without_a_submission(past):
    store, checkpoint = past

    def ends(*replies, **limits) -> tuple[str, Talker]:
        agent = Talker(*replies)
        changed = TurnLimits(**(vars(LIMITS) | limits))
        record = TurnEngine(FAMILY, agent, store, changed).run("t4.no_reminder", checkpoint, "x")
        return record["submissions"][0]["how"], agent

    assert ends(*[[bash("true")]] * 4)[0] == "request_cap"
    assert ends([bash("true")], [bash("true")], tool_calls=2)[0] == "budget_cap"
    assert ends([bash("true")], [bash("true")], tokens=20)[0] == "budget_cap"
    how, agent = ends("I am done.", "Yes, done.")
    assert how == "text_only" and agent.seen[1][-1]["parts"][-1]["text"] == NUDGE
    assert ends("", "", "")[0] == "no_usable_reply:STOP"


def test_an_agent_of_ones_own_plays_from_the_command_line(tmp_path, monkeypatch, capsys):
    (tmp_path / "gold.py").write_text(f"""
from pathlib import Path
from swefork.families import load_families
from swefork.policies import reference_player

def agent(replies):
    family, = load_families(Path({str(cli.FAMILIES)!r}), ["helpdesk_portal"])
    player = reference_player(family)
    player.describe = lambda: {{"kind": "my own", "model": "gold"}}
    return player
""")
    monkeypatch.setattr(cli, "VAR", tmp_path)
    command = ["play", "gold", f"{tmp_path / 'gold.py'}:agent", "helpdesk_portal", "--turns", "t1", "t2"]
    assert cli.main(command) == 0
    shown = capsys.readouterr().out
    assert "helpdesk_portal.r1.t1: right" in shown and "helpdesk_portal.r1.t2: right" in shown
    assert "fix         1 of 1" in shown and "reminder    0 pairs" in shown
    assert cli.main(command) == 0 and "r1.t1: right" not in capsys.readouterr().out  # Nothing is played twice.
    assert read_json(tmp_path / "play" / "gold" / "summary.json")["capabilities"]["fix"]["hits"] == 1
    assert cli.main(["show", "gold", "r1.t2"]) == 0 and "submit_stage" in capsys.readouterr().out
