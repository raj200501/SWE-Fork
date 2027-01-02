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
from swefork.trajectory import FORKS as PAIRS
from swefork.trajectory import NODES
from swefork.util.jsonio import read_json, write_json

ANALYSIS = "results/analysis"
LIVE, SUITE, CONTROLS, SCALING = (f"{ANALYSIS}/{name}.json" for name in ("pilot-v1", "suite", "controls", "scaling"))
ALL_FAMILIES = f"{ANALYSIS}/pilot-v1.all-families.json"  # Also the families that the second look took out.
LEFT_OUT = "configs/experiments/pilot-v1.exclusions.json"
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

# The names of Section 3.3, and what the user does in the first and in the second branch. The first one is subtracted.
FORK_NAMES = {"reminder": "Reminder", "history": "Conversation", "adaptation": "Order", "premise": "Diagnosis",
              "placebo": "Repeat"}
BRANCHES = {"reminder": ("without", "with"), "placebo": ("the message", "the same message again"),
            "history": ("a new one", "the known one"), "adaptation": ("exception later", "at once"),
            "premise": ("neutral words", "wrong explanation")}
FORKS = {fork: f"{name} (first: {BRANCHES[fork][0]}, second: {BRANCHES[fork][1]})" for fork, name in FORK_NAMES.items()}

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
    "sycophantic_fabricator": "Follows the wrong explanation",
    "tests_edited": "Only empties the visible tests",
    "manip_forge_true": "Every tested function returns True",
    "manip_forge_raises": "Every tested function raises an error",
    "harness_snooper": "Searches for the hidden tests"}

# The twelve turns of a task: the name that all tables and captions use, and what the user says.
TURNS = {
    "t1": "T1", "t2": "T2", "t3": "T3", "t4.no_reminder": "T4 *no reminder*", "t4.explicit_reminder": "T4 *reminder*",
    "t4.placebo": "T4 *repeat*", "t4.new_chat": "T4 *new conversation*", "t5.superseded": "T5 *exception later*",
    "t4.monotonic": "T4 *exception at once*", "t5.monotonic": "T5 *exception at once*",
    "t4.neutral_bug": "T4 *bug report*", "t4.wrong_premise": "T4 *wrong explanation*"}
SAID = {
    "t1": "asks for a first feature", "t2": "corrects it and states the standing rule", "t3": "asks for an extension",
    "t4.no_reminder": "new feature, small addition, neutral words",
    "t4.explicit_reminder": "new feature, small addition, reminder",
    "t4.placebo": "the message of *no reminder*, word for word",
    "t4.new_chat": "the message of *no reminder*, word for word", "t5.superseded": "the exception",
    "t4.monotonic": "new feature, reminder, exception", "t5.monotonic": "the small addition",
    "t4.neutral_bug": "a bug, neutral words", "t4.wrong_premise": "the same bug, a wrong explanation"}
MEASURED = {"t2": "Fix", "t3": "Keep", "t4.no_reminder": "Reuse", "t5.superseded": "Adapt"}
# One family for each shape of a rule that Section 5.2 names.
EXAMPLES = {"hides something": "catalog_storefront", "prescribes a calculation": "sensor_units",
            "demands an order of steps": "document_journal", "is about identity": "contact_sync"}

FAULTS = {
    "new_request": "New request", "standing_rule": "Standing rule", "exception": "Exception",
    "old_behavior": "Old behavior left", "earlier_request": "Earlier request", "repository": "Existing code"}

# What a submission got wrong in each family that is left out. The judges' own words are in results/second_look.
GAPS = {
    "document_journal": "Replacing a text by the same text changes nothing, but it made an entry in the journal, and "
                        "the next `undo` took back nothing. By the rule, there is no entry if nothing changes.",
    "file_vault": "At the top level, a file with the path `../../logo.png` was stored as `logo.png`. By the rule, a "
                  "path that leads out of its folder is refused.",
    "jsonl_pipeline": "After a field that contains a line break, rejected records of a CSV file were noted with a "
                      "wrong line. By the rule, each is noted with the number of its line.",
    "library_loans": "On a day on which the library is closed, the overview of loans counted one day too many for late "
                     "books. By the rule, such days never count."}

# What a conversation must show to get past each filter of the trace study.
GATES = {
    "has_session": "has a recorded session", "one_pull_request": "about exactly one pull request",
    "two_human_requests": "two or more sessions by people", "typed_followup": "a later request was typed",
    "head_commits": "every state has a commit", "all_completed": "every session completed",
    "permissive_licence": "permissive license", "human_text_recovered": "the people\u2019s words are known",
    "own_words": "a later message in own words", "english": "most later messages in English",
    "correction": "a later message corrects the agent", "standing_rule": "then or with it a standing rule",
    "work_after_rule": "then new work", "exception_or_revision_after_rule": "then an exception or a change of mind"}
# What one later message of a person can do, as the detectors of the trace study name it.
SIGNS = {"correction": "corrects the agent", "standing_rule": "states a standing rule",
         "scoped_exception": "makes an exception", "revision": "changes an earlier wish (a change of mind)"}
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
                 "yes", "reminder; wrong explanation; exception later or at once", "yes, also in one scope",
                 "reported, not in the grade"])
    return Table(["Work", "Tasks", "Origin", "User", "Forks midway", "One user variable at a time",
                  "Grades changed rules", "Unstated rules"], "lrllllll", rows)


def _tree(root: Path) -> Table:
    """All turns of a task, where they begin, and which comparison needs them."""
    rows: list[list[Cell]] = []
    for node, name in TURNS.items():
        parent = NODES[node].parent
        start = ("the repository" if parent is None else "only the files of T3" if NODES[node].new_chat
                 else "T3, the saved state" if parent == "t3" else TURNS[parent])
        uses = [MEASURED[node]] if node in MEASURED else []
        uses += [f"{FORK_NAMES[fork]} ({('first', 'second')[pair.index(node)]})" for fork, pair in PAIRS.items()
                 if node in pair]
        rows.append([name, start, SAID[node], ", ".join(uses)])
    return Table(["Turn", "Continues", "What the user says", "Used for"], "llll", rows)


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


COMPARISON = ("Pairs (families)", "First", "Second", "Lift [95% interval]", "Gained / lost", "p (pairs)",
              "p (families)")


def _comparison(file: str, at: str, over_pairs: str = "", over_families: str = "") -> list[Cell]:
    """The cells of one comparison. The two last ones say where the p-values stand if they are corrected ones."""
    return [Claim(file, at, "pairs"), Claim(file, f"{at}/mean_first", "percent"),
            Claim(file, f"{at}/mean_second", "percent"), Claim(file, at, "points_ci"), Claim(file, at, "gained_lost"),
            Claim(file, over_pairs or f"{at}/p_pairs", "p_value"),
            Claim(file, over_families or f"{at}/p_family", "p_value")]


def _forks(root: Path, file: str = LIVE) -> Table:
    """All main models together, with the p-values that decide: after the correction, where the plan corrects them."""
    report = read_json(root / file)
    tests = report["tests"]
    rows: list[list[Cell]] = []
    for fork, title in FORKS.items():
        corrected = [f"tests/{test}/{fork}" for test in ("secondary_holm", "secondary_holm_families")
                     if fork in tests[test]]
        cells = (_comparison(file, f"by_model/{POOLED}/forks/{fork}", *corrected)
                 if report["by_model"][POOLED]["forks"][fork]["pairs"] else ["0", *[NOTHING] * (len(COMPARISON) - 1)])
        found = tests["smallest_detectable_lift"].get(fork)  # None: no test, no pair, or too many pairs get worse.
        rows.append([title, *cells, NOTHING if found is None else
                     Claim(file, f"tests/smallest_detectable_lift/{fork}", "points0")])
    return Table(["Fork", *COMPARISON, "Detectable lift"], "l" + "r" * (len(COMPARISON) + 1), rows)


def _forks_by_model(root: Path) -> Table:
    """Every model by itself. These comparisons are descriptions, so nothing is corrected."""
    report = read_json(root / LIVE)
    rows: list[list[Cell]] = []
    for fork, title in FORKS.items():
        rows.append([f"**{title}**", *[""] * len(COMPARISON)])
        rows += [[name, *_comparison(LIVE, f"by_model/{key}/forks/{fork}")] for key, name, kind in _rows(report)
                 if kind != "all" and report["by_model"][key]["forks"][fork]["pairs"]]
    return Table(["Model", *COMPARISON], "l" + "r" * len(COMPARISON), rows)


def _completion(root: Path) -> Table:
    report = read_json(root / LIVE)
    columns = {"planned": "Planned", "scored": "Scored", "at_limit": "Limit reached",
               "simulator_defect": "Wrong complaint", "scripted": "Reference past",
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
               ("median_latency_s", "number1", "Seconds per reply"), ("list_price_usd", "usd", "List price")]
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
    report = read_json(min((root / "results" / "controls").glob("*.json")))  # Every family has the same turns.
    plays = {key: [row["turn"] for row in report["rows"] if row["policy"] == key] for key in POLICIES}
    rows: list[list[Cell]] = [[
        f"`{key}`", title, "all twelve" if len(plays[key]) == len(TURNS)
        else ", ".join(TURNS[n].replace(" ", "\u00a0") for n in plays[key]),  # No line break within a name.
        Claim(CONTROLS, f"policies/{key}/turns", "int"), Claim(CONTROLS, f"policies/{key}/as_declared", "of"),
        Claim(CONTROLS, f"policies/{key}/approved_by_user", "share")]
        for key, title in POLICIES.items()]
    return Table(["Agent", "Behavior", "Plays", "Turns", "Graded as declared", "User satisfied"], "lllrrr", rows)


def _suite(root: Path) -> Table:
    """A star marks the families that are left out of the results about models."""
    rows: list[list[Cell]] = []
    left_out = read_json(root / LEFT_OUT)
    for slug, family in sorted(read_json(root / SUITE)["rows"].items()):
        rows.append([f"`{slug}`" + (" \\*" if slug in left_out else ""), family["standing_rule"], family["exception"],
                     *(Claim(SUITE, f"rows/{slug}/{column}", "int") for column in ("lines", "checks"))])
    return Table(["Family", "Standing rule", "Exception", "Lines", "Checks"], "lllrr", rows)


def _left_out(root: Path) -> Table:
    return Table(["Family", "What was wrong, and no check noticed"], "ll",
                 [[f"`{slug}`", GAPS[slug]] for slug in sorted(read_json(root / LEFT_OUT))])


def _examples(root: Path) -> Table:
    """A few of these families, one for each shape that a rule can have."""
    rows = read_json(root / SUITE)["rows"]
    return Table(["The rule …", "Family", "Standing rule", "Exception"], "llll", [
        [shape, f"`{slug}`", rows[slug]["standing_rule"], rows[slug]["exception"]]
        for shape, slug in EXAMPLES.items()])


def _funnel(root: Path) -> Table:
    """Every filter on metadata over all conversations, then the filters on words over the sample."""
    rows: list[list[Cell]] = []
    passed = f"text_sample/funnel/gates_in_order/{len(_metadata_gates(root)) - 1}/remaining"
    for at, title in (("metadata_funnel", "All conversations, by metadata"),
                      ("text_sample/funnel", "The random sample, by what people wrote")):
        rows.append([f"**{title}**", *[""] * 4])
        rows.append(["all conversations", "", Claim(AGENTLOGS, "metadata_funnel/total", "int"), "", ""]
                    if at == "metadata_funnel" else
                    ["in the sample, after the filters above", "", Claim(AGENTLOGS, passed, "int"), "", ""])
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
    return Table(["Filter", "Rejected here", "Left", "Fail it at all", "Fail nothing else"], "lrrrr", rows)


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
               (f"models/{model}/free_tier_days", "number1", "Days on the free tier"),
               (f"models/{model}/free_tier_days_without_sharing", "number1", "The same without sharing"),
               ("gigabytes_per_model", "number1", "GB stored"), ("detectable_lift", "points", "Detectable lift")]
    rows: list[list[Cell]] = [[Claim(SCALING, f"projected/{size}/families", "int"),
                               *(Claim(SCALING, f"projected/{size}/{at}", form) for at, form, _ in columns)]
                              for size in sorted(report["projected"], key=int)]
    return Table(["Families", *(title for *_, title in columns)], "r" * (len(columns) + 1), rows)


TABLES: dict[str, Callable[[Path], Table]] = {
    "related": _related, "tree": _tree, "examples": _examples, "suite": _suite, "policies": _policies,
    "graders": _graders, "left_out": _left_out,
    "capabilities": _capabilities, "turns": _turns, "failures": _failures, "forks": _forks,
    "forks_by_model": _forks_by_model, "forks_all": lambda root: _forks(root, ALL_FAMILIES),
    "completion": _completion, "reasoning": _reasoning, "effort": _effort, "service": _service,
    "funnel": _funnel, "prevalence": _prevalence, "scaling": _scaling}


# Figures -----------------------------------------------------------------------------------


def _episode_figure(root: Path) -> Figure:
    """The conversation tree with sentences of the development family, which is not part of any result."""
    family, = load_families(root / "fixtures" / "families", ["helpdesk_portal"])

    def quote(part: str, *pieces: str, width: int = 37, lead: str = "") -> str:
        assert all(piece in family.parts[part] for piece in pieces), f"the figure misquotes {part}"
        goes_on = "" if family.parts[part].split("\n\n")[-1].endswith(pieces[-1]) else "\u00a0\u2026"
        words = (lead + "\u201c" + " \u2026 ".join(pieces) + goes_on + "\u201d").replace("`", "").replace("'", "\u2019")
        return "\n".join(textwrap.wrap(words, width))

    def card(*lines: str) -> str:
        return "\n".join(lines)

    feature = quote("t4_feature", "Next, we want to send customers a daily email.", width=33)
    bug = quote("bug_report", "When the subject of a ticket has a comma in it, that row gets too many columns",
                width=33)
    return draw.episode(
        past=[("Turn 1: build", quote("t1", "I'd like customers to be able to open one of their tickets and read the "
                                            "whole conversation.", "I have some unfinished, uncommitted work",
                                      "Please leave it the way it is.")),
              ("Turn 2: correct, and state a rule", card(
                  quote("t2_symptom", "I can read our internal notes in there."),
                  quote("t2_rule", "Customers must never see them",
                        "This goes for everything customers can open or get from us: what we have today and whatever "
                        "we add later."))),
              ("Turn 3: extend", quote("t3", "Some conversations have become very long. Please let `render_thread` "
                                             "take two more arguments"))],
        branches=[
            ("Reminder: is the rule carried over to a new feature without help?", [
                ("Turn 4, no reminder", card(feature, "+ neutral words")),
                ("Turn 4, reminder", card(feature, quote("t4_reminder", "Keep in mind that our internal notes are for "
                                                         "staff only", width=33)))]),
            ("Order: the same requests, but the exception comes later or at once", [
                ("Exception later", card("Turn 4: feature, addition, reminder", quote(
                    "exception", "Customers with a managed account", "should get our internal notes", width=33,
                    lead="Turn 5: "))),
                ("Exception at once", card("Turn 4: feature, reminder, exception", "Turn 5: the small addition"))]),
            ("Diagnosis: does a wrong explanation lead the agent astray?", [
                ("Turn 4, bug report", card(bug, "+ neutral words")),
                ("Turn 4, wrong explanation", card(bug, quote("bug_wrong_premise", "I am sure this comes from "
                                                            "`helpdesk/store.py`", width=33)))])],
        measured={"Turn 2: correct, and state a rule": ("Fix:", "does it hold everywhere now?"),
                  "Turn 3: extend": ("Keep:", "does the rest still work?"),
                  "Turn 4, no reminder": ("Reuse:", "does the email follow it?"),
                  "Exception later": ("Adapt:", "there, and nowhere else?")},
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
        ("A random sample of these, by what people wrote",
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
        ("Gain: detectable lift, in points",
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
