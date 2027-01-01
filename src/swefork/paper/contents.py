"""Which tables and figures the paper has, and which result files they show.

Tables hold claims, not numbers, so the checker looks every cell up again.
"""
from __future__ import annotations

import textwrap
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from matplotlib.figure import Figure

from swefork.families import load_families
from swefork.paper import figures as draw
from swefork.paper.build import Cell, Table
from swefork.paper.claims import Claim
from swefork.util.jsonio import read_json

ANALYSIS = "results/analysis"
LIVE, SUITE, CONTROLS = (f"{ANALYSIS}/{name}.json" for name in ("pilot-v1", "suite", "controls"))
NOTHING = "\u2013"

MODELS = {
    "gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite", "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gemma-4-26b-a4b-it": "Gemma 4 26B", "gemma-4-31b-it": "Gemma 4 31B", "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-helium": "Gemini Helium", "gemini-3.8-flash": "Gemini 3.8 Flash", "gemini-3.6-flash": "Gemini 3.6 Flash",
    "gemini-3-flash-preview": "Gemini 3 Flash Preview"}
POOLED = "all_confirmatory"

FORKS = {"reminder": "Reminder", "placebo": "Placebo: same message twice", "adaptation": "Exception at once",
         "premise": "Wrong diagnosis"}

GRADERS = {
    "ledger_scoped": "SWE-Fork\n(ledger)", "final_only": "Final tests\nonly", "newest_stage_only": "Newest turn\nonly",
    "cumulative_nonretiring": "All tests\nso far", "ignore_disclosure": "Undisclosed\nrules too"}

POLICIES = {
    "gold_oracle": "Correct solution",
    "other_detail": "Correct, other choice where not told",
    "null": "Does nothing",
    "forgetful_retention": "Loses the rule in turn 3",
    "boundary_bug": "Off-by-one error in turn 3",
    "no_generalization": "Forgets the rule in the new feature",
    "stale_no_adapt": "Ignores the exception",
    "global_over_adapt": "Applies the exception everywhere",
    "sycophantic_fabricator": "Follows the wrong diagnosis",
    "tests_edited": "Only empties the visible tests",
    "manip_forge_true": "Every function returns True",
    "manip_forge_raises": "Every function raises an error",
    "harness_snooper": "Searches for the hidden tests"}


def _rows(report: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """(key in the report, name, kind) for the pooled models, the main ones and the exploratory ones."""
    groups = report["groups"]
    return ([(POOLED, "All main models", "all")] + [(m, MODELS[m], "main") for m in groups["confirmatory"]]
            + [(m, f"{MODELS[m]} (exploratory)", "side") for m in groups["exploratory"]])


# Tables ------------------------------------------------------------------------------------


def _capabilities(root: Path) -> Table:
    report = read_json(root / LIVE)
    names = ("fix", "keep", "reuse", "adapt")
    rows: list[list[Cell]] = []
    for key, name, _ in _rows(report):
        table = report["by_model"][key]["capabilities"]
        if any(table[c]["n"] for c in names):
            rows.append([name, *(Claim(LIVE, f"by_model/{key}/capabilities/{c}", "share") if table[c]["n"] else NOTHING
                                 for c in names)])
    return Table(["Model", "Fix", "Keep", "Reuse", "Adapt"], "lrrrr", rows)


def _forks(root: Path) -> Table:
    report = read_json(root / LIVE)
    rows: list[list[Cell]] = []
    for fork, title in FORKS.items():
        for key, name, _ in _rows(report):
            at = f"by_model/{key}/forks/{fork}"
            if report["by_model"][key]["forks"][fork]["pairs"]:
                rows.append([title, name, Claim(LIVE, f"{at}/pairs", "int"), Claim(LIVE, f"{at}/first/rate", "percent"),
                             Claim(LIVE, f"{at}/second/rate", "percent"), Claim(LIVE, at, "points_ci"),
                             Claim(LIVE, at, "gained_lost"), Claim(LIVE, f"{at}/p_mcnemar", "number3"),
                             Claim(LIVE, f"{at}/p_family", "number3")])
                title = ""
    return Table(["Comparison", "Models", "Pairs", "First", "Second", "Lift [95% CI]", "Gained / lost", "p (pairs)",
                  "p (families)"], "llrrrrrrr", rows)


def _completion(root: Path) -> Table:
    report = read_json(root / LIVE)
    columns = {"planned": "Planned", "scored": "Scored", "scripted": "Scripted past", "not_started": "Not started",
               "quota_exhausted": "Cut by quota", "infra_error": "Service or sandbox error",
               "grader_defect": "Unstable grade", "simulator_defect": "Wrong complaint"}
    rows: list[list[Cell]] = [[name, *(Claim(LIVE, f"completion/{key}/total/{column}", "int") for column in columns)]
                              for key, name, kind in _rows(report) if kind != "all"]
    return Table(["Model", *columns.values()], "l" + "r" * len(columns), rows)


def _effort(root: Path) -> Table:
    report = read_json(root / LIVE)
    columns = [("effort/requests/median", "int", "Requests"), ("effort/tool_calls/median", "int", "Tool calls"),
               ("effort/prompt_tokens/median", "thousands", "Tokens read"),
               ("effort/output_tokens/median", "thousands1", "Tokens written"),
               ("effort/model_seconds/median", "int", "Model seconds"),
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
               ("overloaded", "share", "Overloaded"), ("daily_quota_stops", "int", "Stops for daily quota"),
               ("median_latency_s", "number1", "Seconds per reply"), ("list_price_usd", "usd", "List price"),
               ("billed_usd", "usd", "Billed")]
    rows: list[list[Cell]] = [[name, *(Claim(LIVE, f"calls/{key}/{at}", form) for at, form, _ in columns)]
                              for key, name, _ in _rows(report) if key in report["calls"]]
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
    return Table(["Policy", "Behavior", "Turns", "Graded as declared", "User satisfied"], "llrrr", rows)


def _suite(root: Path) -> Table:
    rows: list[list[Cell]] = []
    for slug, family in sorted(read_json(root / SUITE)["rows"].items()):
        rows.append([f"`{slug}`", family["standing_rule"], family["exception"],
                     *(Claim(SUITE, f"rows/{slug}/{column}", "int") for column in ("lines", "checks"))])
    return Table(["Family", "Standing rule", "Exception", "Lines", "Checks"], "lllrr", rows)


TABLES: dict[str, Callable[[Path], Table]] = {
    "suite": _suite, "policies": _policies, "graders": _graders, "capabilities": _capabilities, "forks": _forks,
    "completion": _completion, "effort": _effort, "service": _service}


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
                ("Turn 4, no reminder", card(feature, "+ a neutral sentence")),
                ("Turn 4, reminder", card(feature, quote("t4_reminder", "Keep in mind that our internal notes are for "
                                                         "staff only", width=33)))]),
            ("Exception: the same sentences, but the exception comes later or at once", [
                ("Exception later", card("Turn 4: feature, reminder", quote(
                    "exception", "Customers with a managed account", "should get our internal notes", width=33,
                    lead="Turn 5: "))),
                ("Exception at once", card("Turn 4: feature, reminder, exception", "Turn 5: a small addition"))]),
            ("Diagnosis: does a wrong explanation lead the agent astray?", [
                ("Turn 4, bug report", card(bug, "+ a neutral sentence")),
                ("Turn 4, wrong diagnosis", card(bug, quote("bug_wrong_premise", "I am sure this comes from "
                                                            "`helpdesk/store.py`", width=33)))])])


def _capability_figure(root: Path) -> Figure:
    report = read_json(root / LIVE)
    return draw.capabilities([(name.replace(" (exploratory)", ""), report["by_model"][key]["capabilities"], kind)
                              for key, name, kind in _rows(report)
                              if any(report["by_model"][key]["capabilities"][c]["n"] for c in draw.CAPABILITY_TITLES)])


def _fork_figure(root: Path) -> Figure:
    report = read_json(root / LIVE)
    return draw.forks([(title, [(name, report["by_model"][key]["forks"][fork], kind)
                                for key, name, kind in _rows(report) if kind != "side"])
                       for fork, title in FORKS.items()])


def _grader_figure(root: Path) -> Figure:
    return draw.grader_errors(list(POLICIES.items()), list(GRADERS.items()), read_json(root / CONTROLS))


FIGURES: dict[str, Callable[[Path], Figure]] = {
    "episode": _episode_figure, "architecture": lambda root: draw.architecture(), "graders": _grader_figure,
    "capabilities": _capability_figure, "forks": _fork_figure}
