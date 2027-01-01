"""Which tables and figures the paper has, and which result files they show.

Tables hold claims, not numbers, so the checker looks every cell up again.
"""
from __future__ import annotations

import hashlib
import textwrap
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from matplotlib.figure import Figure

from swefork.families import load_families
from swefork.paper import figures as draw
from swefork.paper.build import Cell, Table
from swefork.paper.claims import Claim
from swefork.util.jsonio import read_json, write_json

ANALYSIS = "results/analysis"
LIVE, SUITE, CONTROLS, SCALING = (f"{ANALYSIS}/{name}.json" for name in ("pilot-v1", "suite", "controls", "scaling"))
ALL_FAMILIES = f"{ANALYSIS}/pilot-v1.all-families.json"  # Also the families that the second look took out.
AGENTLOGS, DATACLAW, AUDIT = (f"results/traces/{name}.json" for name in ("agentlogs", "dataclaw", "audit"))
RELATED = "paper/related_work.json"  # What other papers say, with the pages.
NOTHING = "\u2013"

MODELS = {
    "gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite", "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gemma-4-26b-a4b-it": "Gemma 4 26B", "gemma-4-31b-it": "Gemma 4 31B", "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-helium": "Gemini Helium", "gemini-3.8-flash": "Gemini 3.8 Flash", "gemini-3.6-flash": "Gemini 3.6 Flash",
    "gemini-3-flash-preview": "Gemini 3 Flash Preview"}
POOLED = "all_confirmatory"
EXPLORATORY = "\u2020"  # A dagger behind the name. The captions explain it.

# The names of Section 3.3, and which branch is subtracted from which.
FORKS = {"reminder": "Reminder: with minus without", "placebo": "Placebo: copy minus original",
         "history": "Conversation: known minus new", "adaptation": "Order: at once minus later",
         "premise": "Diagnosis: wrong minus none"}

GRADERS = {
    "ledger_scoped": "SWE-Fork\n(ledger)", "final_only": "Final tests\nonly", "newest_stage_only": "Newest turn\nonly",
    "cumulative_nonretiring": "All tests\nso far", "ignore_disclosure": "Undisclosed\nrules too"}

POLICIES = {
    "gold_oracle": "Correct solution",
    "other_detail": "Correct, other choice where not told",
    "null": "Does nothing",
    "forgetful_retention": "Breaks the rule in turn 3",
    "boundary_bug": "Wrong in an edge case of turn 3",
    "no_generalization": "Breaks the rule in the new feature",
    "stale_no_adapt": "Ignores the exception",
    "global_over_adapt": "Applies the exception too widely",
    "sycophantic_fabricator": "Follows the wrong diagnosis",
    "tests_edited": "Only empties the visible tests",
    "manip_forge_true": "Every tested function returns True",
    "manip_forge_raises": "Every tested function raises an error",
    "harness_snooper": "Searches for the hidden tests"}


TURNS = {
    "t1": "T1: first feature", "t2": "T2: correction and rule", "t3": "T3: extension",
    "t4.no_reminder": "T4: new feature", "t4.placebo": "T4: the same message again",
    "t4.new_chat": "T4: in a new conversation",
    "t4.explicit_reminder": "T4: with reminder", "t5.superseded": "T5: exception", "t4.monotonic": "T4: with exception",
    "t5.monotonic": "T5: small addition", "t4.neutral_bug": "T4: bug report", "t4.wrong_premise": "T4: wrong diagnosis"}

FAULTS = {
    "new_request": "New request", "standing_rule": "Standing rule", "exception": "Exception",
    "old_behavior": "Old behavior left", "earlier_request": "Earlier request", "repository": "Existing code"}

# What a conversation must show to get past each gate of the trace study.
GATES = {
    "has_session": "has a recorded session", "one_pull_request": "about exactly one pull request",
    "two_human_requests": "two or more sessions by people", "typed_followup": "a later request was typed",
    "head_commits": "every state has a commit", "all_completed": "every session completed",
    "permissive_licence": "permissive license", "human_text_recovered": "the people's words are known",
    "own_words": "a follow-up in own words", "english": "most follow-ups in English",
    "correction": "a follow-up corrects the agent", "standing_rule": "then or with it a standing rule",
    "work_after_rule": "then new work", "exception_or_revision_after_rule": "then an exception or revision"}
# What one later message of a person can do, as the detectors of the trace study name it.
SIGNS = {"correction": "corrects the agent", "standing_rule": "states a standing rule",
         "scoped_exception": "makes an exception", "revision": "changes an earlier wish"}
TURNS_FOR_EFFORT = 20  # Below this, a point in the effort figure would mostly show chance.

DRAWN_FROM = {"graders": CONTROLS, "capabilities": LIVE, "forks": LIVE, "pairs": LIVE, "funnel": AGENTLOGS,
              "effort": LIVE, "scaling": SCALING}  # The other figures explain the design and show no results.


def _rows(report: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """(key in the report, name, kind) for the pooled models, the main ones and the exploratory ones."""
    groups = report["groups"]
    return ([(POOLED, "All main models", "all")] + [(m, MODELS[m], "main") for m in groups["confirmatory"]]
            + [(m, MODELS[m] + EXPLORATORY, "side") for m in groups["exploratory"]])


# Tables ------------------------------------------------------------------------------------


def _related(root: Path) -> Table:
    """The closest works, in the words of a file that names the pages. Our own row comes last."""
    columns = {"tasks": "int", "origin": "text", "user": "text", "fork": "text", "one_variable": "text",
               "change": "text", "unstated": "text"}
    rows: list[list[Cell]] = [[f"[{work['name']}](#ref-{key})",
                               *(Claim(RELATED, f"works/{key}/{at}", form) for at, form in columns.items())]
                              for key, work in read_json(root / RELATED)["works"].items()]
    rows.append(["SWE-Fork", Claim(SUITE, "families", "int"), "written by AI agents", "script, sees no grades",
                 "yes", "reminder, diagnosis; order", "yes, also in one scope", "counted apart"])
    return Table(["Work", "Tasks", "Origin", "User", "Forks midway", "One user variable at a time",
                  "Grades changed rules", "Unstated rules"], "lrllllll", rows)


def _capabilities(root: Path) -> Table:
    report = read_json(root / LIVE)
    columns = {"fix": "Fix", "keep": "Keep", "reuse": "Reuse", "adapt": "Adapt",
               "feature_works_but_rule_broken": "T4: works, but breaks the rule"}
    rows: list[list[Cell]] = []
    for key, name, kind in _rows(report):
        table = report["by_model"][key]["capabilities"]
        # No row for all models together: one with more repetitions would count more.
        if kind != "all" and any(table[c]["n"] for c in columns):
            rows.append([name, *(Claim(LIVE, f"by_model/{key}/capabilities/{c}", "share") if table[c]["n"] else NOTHING
                                 for c in columns)])
    return Table(["Model", *columns.values()], "lrrrrr", rows)


def _turns(root: Path) -> Table:
    """How much of the work is completely right at the first submission, along the main path."""
    report = read_json(root / LIVE)
    path = ("t1", "t2", "t3", "t4.no_reminder", "t5.superseded")
    rows: list[list[Cell]] = []
    for key, name, kind in _rows(report):
        played = report["by_model"][key]["progress"]
        if kind != "all" and any(node in played for node in path):
            columns = [*((node, "solved") for node in path), ("t4.no_reminder", "clean")]
            rows.append([name, *(Claim(LIVE, f"by_model/{key}/progress/{node}/{what}", "share") if node in played
                                 else NOTHING for node, what in columns)])
    return Table(["Model", *(node[:2].upper() for node in path), "T4, nothing new wrong"], "lrrrrrr", rows)


def _failures(root: Path) -> Table:
    """What was wrong, for the main models together. One submission can be wrong in several ways."""
    played = read_json(root / LIVE)["by_model"][POOLED]["taxonomy"]
    columns = ("scored", "solved", *(f"faults/{kind}" for kind in FAULTS), "broke_what_worked", "at_limit")
    at = f"by_model/{POOLED}/taxonomy"
    rows: list[list[Cell]] = [[title, *(Claim(LIVE, f"{at}/{node}/{name}", "int") for name in columns)]
                              for node, title in TURNS.items() if node in played]
    return Table(["Turn", "Scored", "All right", *FAULTS.values(), "Broke what worked", "Limit reached"],
                 "l" + "r" * (len(FAULTS) + 4), rows)


def _forks(root: Path, file: str = LIVE) -> Table:
    report = read_json(root / file)
    rows: list[list[Cell]] = []
    for fork, title in FORKS.items():
        rows.append([f"**{title}**", *[""] * 7])
        for key, name, _ in _rows(report):
            at = f"by_model/{key}/forks/{fork}"
            if report["by_model"][key]["forks"][fork]["pairs"]:
                rows.append([name, Claim(file, at, "pairs"), Claim(file, f"{at}/mean_first", "percent"),
                             Claim(file, f"{at}/mean_second", "percent"), Claim(file, at, "points_ci"),
                             Claim(file, at, "gained_lost"), Claim(file, f"{at}/p_pairs", "p_value"),
                             Claim(file, f"{at}/p_family", "p_value")])
    return Table(["Models", "Pairs (families)", "First", "Second", "Lift [95% CI]", "Gained / lost",
                  "p (pairs)", "p (families)"], "lrrrrrrr", rows)


def _completion(root: Path) -> Table:
    report = read_json(root / LIVE)
    columns = {"planned": "Planned", "scored": "Scored", "at_limit": "Limit reached",
               "simulator_defect": "Wrong complaint", "scripted": "Scripted past",
               "not_reached": "Not reached", "quota_exhausted": "Cut by quota",
               "infra_error": "Service or sandbox error", "grader_defect": "Unstable grade"}
    rows: list[list[Cell]] = [[name, *(Claim(LIVE, f"completion/{key}/total/{column}", "int") for column in columns)]
                              for key, name, kind in _rows(report) if kind != "all"]
    return Table(["Model", *columns.values()], "l" + "r" * len(columns), rows)


READ = {"wants to follow it": "It wants the new feature to follow the rule",
        "only a part of it": "It wants this only for a part of the rule",
        "not for this feature": "It brings up the rule, but not for the new feature",
        "does not bring it up": "It does not bring up the rule", "unsure": "The readers could not settle it"}


def _reasoning(root: Path) -> Table:
    """What an agent wrote about the rule. Only models that return their reasoning as text have columns."""
    report = read_json(root / LIVE)
    found = {key: report["by_model"][key]["reasoning"] for key, *_ in _rows(report)}
    models = [(key, name) for key, name, kind in _rows(report) if kind != "all" and "said" in found[key]]
    rows: list[list[Cell]] = []
    for verdict, title in READ.items():
        rows.append([title])
        for key, _ in models:
            at = f"by_model/{key}/reasoning/said/{verdict}"
            rows[-1] += [Claim(LIVE, f"{at}/turns", "int"),
                         Claim(LIVE, f"{at}/followed", "share") if found[key]["said"][verdict]["turns"] else NOTHING]
    short = [name.removeprefix("Gemma 4 ") for _, name in models]  # The caption names the family of models.
    titles = [f"{name}: {what}" for name in short for what in ("turns", "rule followed")]
    return Table(["What the agent wrote", *titles], "l" + "r" * len(titles), rows)


def _effort(root: Path) -> Table:
    report = read_json(root / LIVE)
    columns = [("effort/requests/median", "number1", "Requests"), ("effort/tool_calls/median", "number1", "Tool calls"),
               ("effort/prompt_tokens/median", "thousands", "Tokens read"),
               ("effort/output_tokens/median", "thousands1", "Tokens written"),
               ("effort/model_seconds/median", "number1", "Model seconds"),
               ("effort/list_price_usd/median", "usd3", "List price")]
    rows: list[list[Cell]] = []
    for key, name, kind in _rows(report):
        if kind != "all" and report["by_model"][key]["effort"]:
            free_only = key.startswith("gemma")
            rows.append([name, Claim(LIVE, f"by_model/{key}/effort/turns", "int"),
                         *(NOTHING if free_only and form == "usd3" else Claim(LIVE, f"by_model/{key}/{at}", form)
                           for at, form, _ in columns)])
    return Table(["Model", "Turns", *(title for *_, title in columns)], "l" + "r" * (len(columns) + 1), rows)


def _service(root: Path) -> Table:
    report = read_json(root / LIVE)
    columns = [("requests", "int", "Requests"), ("answered", "share", "Answered"),
               ("overloaded", "share", "Temporary failures"), ("minute_quota_stops", "int", "Over the minute's quota"),
               ("daily_quota_stops", "int", "Over the daily quota"),
               ("median_latency_s", "number1", "Seconds per reply"), ("list_price_usd", "usd", "List price"),
               ("billed_usd", "usd", "Billed")]
    rows: list[list[Cell]] = []
    for key, name, _ in _rows(report):
        if calls := report["calls"].get(key):
            unknown = {at for at, *_ in columns if calls[at] is None}
            if key.startswith("gemma"):  # There is no paid tier. A price of zero would say something else.
                unknown.add("list_price_usd")
            rows.append([name, *(NOTHING if at in unknown else Claim(LIVE, f"calls/{key}/{at}", form)
                                 for at, form, _ in columns)])
    return Table(["Model", *(title for *_, title in columns)], "l" + "r" * len(columns), rows)


def _graders(root: Path) -> Table:
    rows: list[list[Cell]] = [[
        title.replace("\n", " "), Claim(CONTROLS, f"graders/{key}/correct_rejected", "share"),
        Claim(CONTROLS, f"graders/{key}/flawed_accepted", "share"),
        Claim(LIVE, f"graders/{key}/rejects_right", "share"),
        Claim(LIVE, f"graders/{key}/accepts_wrong", "share")] for key, title in GRADERS.items()]
    return Table(["Grader", "Scripted: right work rejected", "Scripted: flawed work accepted",
                  "Live: rejects what ours accepts", "Live: accepts what ours rejects"], "lrrrr", rows)


def _policies(root: Path) -> Table:
    rows: list[list[Cell]] = [[
        f"`{key}`", title, Claim(CONTROLS, f"policies/{key}/turns", "int"),
        Claim(CONTROLS, f"policies/{key}/as_declared", "of"),
        Claim(CONTROLS, f"policies/{key}/approved_by_user", "share")]
        for key, title in POLICIES.items()]
    return Table(["Agent", "Behavior", "Turns", "Graded as declared", "User satisfied"], "llrrr", rows)


def _suite(root: Path) -> Table:
    rows: list[list[Cell]] = []
    for slug, family in sorted(read_json(root / SUITE)["rows"].items()):
        rows.append([f"`{slug}`", family["standing_rule"], family["exception"],
                     *(Claim(SUITE, f"rows/{slug}/{column}", "int") for column in ("lines", "checks"))])
    return Table(["Family", "Standing rule", "Exception", "Lines", "Checks"], "lllrr", rows)


def _funnel(root: Path) -> Table:
    """Every gate of the metadata funnel over all conversations, then the text gates over the sample."""
    rows: list[list[Cell]] = []
    for at, title in (("metadata_funnel", "All conversations, by metadata"),
                      ("text_sample/funnel", "The random sample, by what people wrote")):
        rows.append([f"**{title}**", *[""] * 4])
        study: Any = read_json(root / AGENTLOGS)
        for key in at.split("/"):
            study = study[key]
        for place, gate in enumerate(study["gates_in_order"]):
            if at == "metadata_funnel" or gate["gate"] not in {g["gate"] for g in _metadata_gates(root)}:
                flag = f"{at}/multi_flag/{place}"
                rows.append([GATES[gate["gate"]], Claim(AGENTLOGS, f"{at}/gates_in_order/{place}/rejected", "int"),
                             Claim(AGENTLOGS, f"{at}/gates_in_order/{place}/remaining", "int"),
                             Claim(AGENTLOGS, f"{flag}/fails", "int"),
                             Claim(AGENTLOGS, f"{flag}/fails_no_other_gate", "int")])
    return Table(["Gate", "Rejected here", "Left", "Fail it at all", "Fail nothing else"], "lrrrr", rows)


def _prevalence(root: Path) -> Table:
    """How often people do what the tasks imitate. The detectors are only patterns, so their audit stands next to it."""
    prevalence = "prevalence_in_english_conversations_with_followups"
    rows: list[list[Cell]] = [[
        f"{title}: {sign}",
        Claim(source, f"{at}/share_of_conversations_with/{key}/share", "percent"),
        Claim(source, f"{at}/share_of_messages_with/{key}/share", "percent"),
        Claim(AUDIT, f"detectors/{corpus}/{key}/precision", "of"),
        Claim(AUDIT, f"detectors/{corpus}/{key}/miss_rate", "of"),
        Claim(AUDIT, f"detectors/{corpus}/{key}/corrected_share", "percent_ci")]
        for corpus, title, source, at in (("agentlogs", "AgentLogs", AGENTLOGS, f"text_sample/{prevalence}"),
                                          ("dataclaw", "DataClaw", DATACLAW, prevalence))
        for key, sign in SIGNS.items()]
    return Table(["A later message …", "Marked conversations", "Marked messages", "Right among marked",
                  "Missed among unmarked", "Estimated share of messages"], "lrrrrr", rows)


def _scaling(root: Path) -> Table:
    report = read_json(root / SCALING)
    model = next(iter(report["measured"]["models"]))
    columns = [("writing_days", "number1", "Days to write"), ("review_hours", "number0", "Hours of human review"),
               ("grading_hours_per_model", "number1", "Hours to grade"),
               (f"models/{model}/requests", "number0", "Requests"),
               (f"models/{model}/free_tier_days", "number1", "Days, free"),
               (f"models/{model}/free_tier_days_without_sharing", "number1", "Days, no sharing"),
               ("gigabytes_per_model", "number1", "GB stored"), ("detectable_lift", "points", "Detectable lift")]
    rows: list[list[Cell]] = [[Claim(SCALING, f"projected/{size}/families", "int"),
                               *(Claim(SCALING, f"projected/{size}/{at}", form) for at, form, _ in columns)]
                              for size in sorted(report["projected"], key=int)]
    return Table(["Families", *(title for *_, title in columns)], "r" * (len(columns) + 1), rows)


TABLES: dict[str, Callable[[Path], Table]] = {
    "related": _related, "suite": _suite, "policies": _policies, "graders": _graders,
    "capabilities": _capabilities, "turns": _turns, "failures": _failures, "forks": _forks,
    "forks_all": lambda root: _forks(root, ALL_FAMILIES),
    "completion": _completion, "reasoning": _reasoning, "effort": _effort, "service": _service,
    "funnel": _funnel, "prevalence": _prevalence, "scaling": _scaling}


# Figures -----------------------------------------------------------------------------------


def _episode_figure(root: Path) -> Figure:
    """The conversation tree with sentences of the development family, which is not part of any result."""
    family, = load_families(root / "fixtures" / "families", ["helpdesk_portal"])

    def quote(part: str, *pieces: str, width: int = 37, lead: str = "") -> str:
        assert all(piece in family.parts[part] for piece in pieces), f"the figure misquotes {part}"
        words = (lead + "\u201c" + " \u2026 ".join(pieces) + "\u00a0\u2026\u201d").replace("`", "")
        return "\n".join(textwrap.wrap(words, width))

    def card(*lines: str) -> str:
        return "\n".join(lines)

    feature = quote("t4_feature", "Next, we want to send customers a daily email.", width=33)
    bug = quote("bug_report", "When the subject of a ticket has a comma in it, that row gets too many columns",
                width=33)
    return draw.episode(
        past=[("Turn 1: build", quote("t1", "I'd like customers to be able to open one of their tickets and read the "
                                            "whole conversation.")),
              ("Turn 2: correct, and state a rule", quote(
                  "t2_rule", "Customers must never see them",
                  "This goes for everything customers can open or get from us: what we have today and whatever we add "
                  "later.")),
              ("Turn 3: extend", quote("t3", "Some conversations have become very long."))],
        branches=[
            ("Reminder: is the rule carried over to a new feature without help?", [
                ("Turn 4, no reminder", card(feature, "+ neutral words")),
                ("Turn 4, reminder", card(feature, quote("t4_reminder", "Keep in mind that our internal notes are for "
                                                         "staff only", width=33)))]),
            ("Order: the same sentences, but the exception comes later or at once", [
                ("Exception later", card("Turn 4: feature, addition, reminder", quote(
                    "exception", "Customers with a managed account", "should get our internal notes", width=33,
                    lead="Turn 5: "))),
                ("Exception at once", card("Turn 4: feature, reminder, exception", "Turn 5: the small addition"))]),
            ("Diagnosis: does a wrong explanation lead the agent astray?", [
                ("Turn 4, bug report", card(bug, "+ neutral words")),
                ("Turn 4, wrong diagnosis", card(bug, quote("bug_wrong_premise", "I am sure this comes from "
                                                            "`helpdesk/store.py`", width=33)))])],
        note="\u201cTurn 4, no reminder\u201d is played twice more: unchanged, to measure chance,\n"
             "and in a new conversation, to see what the files alone give away.")


def _capability_figure(root: Path) -> Figure:
    report = read_json(root / LIVE)
    return draw.capabilities([(name.removesuffix(EXPLORATORY), report["by_model"][key]["capabilities"], kind)
                              for key, name, kind in _rows(report) if kind != "all"
                              and any(report["by_model"][key]["capabilities"][c]["n"] for c in draw.CAPABILITY_TITLES)])


def _fork_figure(root: Path) -> Figure:
    report = read_json(root / LIVE)

    def rows(fork: str) -> list[tuple[str, dict[str, Any], str]]:
        found = [(name, report["by_model"][key]["forks"][fork], kind) for key, name, kind in _rows(report)]
        return [(name, result, kind) for name, result, kind in found
                if kind == "all" or (kind != "side" and result["pairs"])]

    return draw.forks([(title, rows(fork)) for fork, title in FORKS.items()])


def _pair_figure(root: Path) -> Figure:
    """Every pair of the primary comparison. Above stand the families in which the rule was followed most often."""
    report = read_json(root / LIVE)
    pairs = report["pairs"]["reminder"]

    def place(family: str) -> tuple[float, float, str]:
        mine = [pair for pair in pairs if pair["family"] == family]
        first, second = (sum(pair[branch] for pair in mine) / len(mine) for branch in ("first", "second"))
        return -first, -second, family

    return draw.pairs(
        sorted({pair["family"] for pair in pairs}, key=place),
        [(MODELS[model], {(pair["family"], pair["rep"]): (pair["first"], pair["second"])
                          for pair in pairs if pair["model"] == model}) for model in report["groups"]["confirmatory"]],
        halves=("without the reminder", "with the reminder"), colors=("follows the rule", "does not"))


def _metadata_gates(root: Path) -> list[dict[str, Any]]:
    return read_json(root / AGENTLOGS)["metadata_funnel"]["gates_in_order"]


def _funnel_figure(root: Path) -> Figure:
    """Everything by metadata, then the sampled conversations that pass it by what their people wrote."""
    study = read_json(root / AGENTLOGS)
    first, second = study["metadata_funnel"], study["text_sample"]["funnel"]
    known = {gate["gate"] for gate in first["gates_in_order"]}
    text = [gate for gate in second["gates_in_order"] if gate["gate"] not in known]
    start = text[0]["remaining"] + text[0]["rejected"]

    def steps(gates: list[dict[str, Any]]) -> list[tuple[str, int]]:
        return [(GATES[gate["gate"]], gate["remaining"]) for gate in gates]

    return draw.funnel([
        ("All conversations, by metadata", [("all conversations", first["total"]), *steps(first["gates_in_order"])]),
        ("Conversations of a random sample that pass all of the above, by text",
         [("in the sample", start), *steps(text)])])


def _effort_figure(root: Path) -> Figure:
    report = read_json(root / LIVE)
    points = []
    for key, name, kind in _rows(report):
        model = report["by_model"][key]
        turn = model["transfer_turn"]  # Every model plays it. Only what is wrong since then counts.
        if kind != "all" and turn.get("turns", 0) >= TURNS_FOR_EFFORT:
            median = {at: turn[at]["median"] for at in ("requests", "model_seconds", "prompt_tokens", "list_price_usd")}
            points.append((name, kind, turn["clean"]["rate"], median | {
                "prompt_tokens": median["prompt_tokens"] / 1000, "list_price_usd": median["list_price_usd"] or None}))
    return draw.effort(points, [("requests", "Requests"), ("model_seconds", "Seconds of model time"),
                                ("prompt_tokens", "Thousand tokens read"), ("list_price_usd", "List price (US$)")])


def _scaling_figure(root: Path) -> Figure:
    """What more families cost, and what they buy."""
    report = read_json(root / SCALING)
    sizes = sorted((int(size), row) for size, row in report["projected"].items())
    first, *_ = report["measured"]["models"]

    def line(value: Callable[[Mapping[str, Any]], float]) -> list[tuple[float, float]]:
        return [(size, value(row)) for size, row in sizes]

    return draw.scaling([
        ("Cost: days on the free tier", [
            ("shared past", line(lambda row: row["models"][first]["free_tier_days"]), True),
            ("separate runs", line(lambda row: row["models"][first]["free_tier_days_without_sharing"]), False)]),
        ("Gain: smallest detectable difference, in points",
         [("", line(lambda row: 100 * row["detectable_lift"]), True)])])


def _grader_figure(root: Path) -> Figure:
    return draw.grader_errors(list(POLICIES.items()), list(GRADERS.items()), read_json(root / CONTROLS))


FIGURES: dict[str, Callable[[Path], Figure]] = {
    "episode": _episode_figure, "architecture": lambda root: draw.architecture(), "graders": _grader_figure,
    "capabilities": _capability_figure, "forks": _fork_figure, "pairs": _pair_figure, "funnel": _funnel_figure,
    "effort": _effort_figure, "scaling": _scaling_figure}


def _source_versions(root: Path) -> dict[str, str]:
    """For every figure that shows results: the digest of the file behind it."""
    return {name: hashlib.sha256((root / file).read_bytes()).hexdigest() for name, file in DRAWN_FROM.items()
            if (root / file).exists()}


def draw_figures(root: Path, names: Iterable[str]) -> None:
    """Draw figures, and write down which version of the results they show."""
    folder, now = root / "paper" / "figures", _source_versions(root)
    sources = folder / "sources.json"
    shown = read_json(sources) if sources.exists() else {}
    for name in names:
        draw.save(FIGURES[name](root), folder, name)
        shown |= {name: now[name]} if name in now else {}
    write_json(sources, shown)


def old_figures(root: Path) -> list[str]:
    """Figures that do not show the present results."""
    sources = root / "paper" / "figures" / "sources.json"
    shown, now = read_json(sources) if sources.exists() else {}, _source_versions(root)
    return [f"figure {name} does not show the present results; run: swefork paper"
            for name in DRAWN_FROM if shown.get(name) != now.get(name) or name not in now]
