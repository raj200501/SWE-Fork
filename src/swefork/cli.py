"""Command line entry point: ``swefork <command>``."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from swefork.trajectory import NODES

ROOT = Path(__file__).resolve().parents[2]
VAR = ROOT / "var"  # Local runtime state, never committed.
FAMILIES = ROOT / "fixtures" / "families"


def _client():
    from swefork.llm.costs import CostLedger
    from swefork.llm.gemini import GeminiClient
    from swefork.llm.guard import FreeTierGuard

    return GeminiClient(FreeTierGuard(VAR / "HALT.json"), CostLedger(VAR / "calls.sqlite3"))


def cmd_probe(args: argparse.Namespace) -> int:
    """List models and send one tool-calling request to each allowlisted model."""
    from swefork.llm.probe import probe_all
    from swefork.util.clock import iso, quota_day, utc_now
    from swefork.util.jsonio import write_json

    client = _client()
    now = utc_now()
    report = {"at": iso(now), "quota_day": quota_day(now)} | probe_all(client, args.models or None)
    stamp = report["at"].replace(":", "").replace("-", "")
    out = ROOT / "results" / "probe" / f"{stamp}.json"
    write_json(out, report, exclusive=True)
    for row in report["results"]:
        print(f"{row['model']:<24} {row['status']:<14} version={row['model_version']} "
              f"latency_ms={row['latency_ms']} out={row['output_tokens']} {row['detail'] or ''}")
    print(f"wrote {out.relative_to(ROOT)}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """Run gates E1-E8 on task families in real containers."""
    import time

    from swefork.families import FamilyError, load_families
    from swefork.util.jsonio import write_json
    from swefork.validate import validate

    if not args.all and not args.families:
        print("name at least one family, or pass --all", file=sys.stderr)
        return 2
    try:
        families = load_families(FAMILIES, args.families)
    except FamilyError as error:
        print(f"malformed: {error}", file=sys.stderr)
        return 1
    failed = 0
    for family in families:
        started = time.monotonic()
        print(f"{family.slug}: the gates run"
              f"{', every probe in a container of its own. This takes some minutes.' if args.isolated else '.'}",
              file=sys.stderr)
        try:
            report = validate(family, isolated=args.isolated)
        except FamilyError as error:
            print(f"{error}; no report", file=sys.stderr)
            failed += 1
            continue
        marks = " ".join(f"{gate}:{'ok' if not found else 'FAIL'}" for gate, found in report.problems.items())
        print(f"{family.slug:<24} {marks}  ({time.monotonic() - started:.0f} s)", flush=True)
        for gate, found in report.problems.items():
            for problem in found:
                print(f"    {gate}: {problem}")
        failed += not report.passed
        if args.write:
            mode = "isolated" if args.isolated else "shared"
            write_json(ROOT / "results" / "validation" / f"{family.slug}.json", report.to_json() | {"containers": mode})
    print(f"{len(families) - failed} of {len(families)} families passed")
    return 1 if failed else 0


def cmd_controls(args: argparse.Namespace) -> int:
    """Run scripted agents with known flaws on task families. Every grade must come out as declared."""
    import tempfile
    import time

    from swefork.controls import run_controls
    from swefork.families import FamilyError, load_families
    from swefork.sandbox.docker import remove_leftovers
    from swefork.util.jsonio import write_json

    if not args.all and not args.families:
        print("name at least one family, or pass --all", file=sys.stderr)
        return 2
    wrong = 0
    VAR.mkdir(exist_ok=True)
    remove_leftovers()
    for family in load_families(FAMILIES, args.families):
        started = time.monotonic()
        print(f"{family.slug}: the scripted agents play their turns. This takes some minutes.", file=sys.stderr)
        try:
            with tempfile.TemporaryDirectory(dir=VAR, prefix="controls-") as folder:
                report = run_controls(family, Path(folder), args.parallel)
        except FamilyError as error:
            print(f"{error}; no report", file=sys.stderr)
            wrong += 1
            continue
        bad = [row for row in report["rows"] if not row["as_expected"]]
        print(f"{family.slug:<24} {len(report['rows']) - len(bad)} of {len(report['rows'])} turns graded as declared"
              f"  ({time.monotonic() - started:.0f} s)", flush=True)
        for row in bad:
            print(f"    {row['policy']} at {row['turn']}: {row['problem']}")
        wrong += len(bad)
        if args.write:
            write_json(ROOT / "results" / "controls" / f"{family.slug}.json", report)
    return 1 if wrong else 0


def cmd_mutation(args: argparse.Namespace) -> int:
    """Change reference solutions in small random places and count how often the hidden checks notice."""
    from swefork.families import load_families
    from swefork.mutation import mutation_test
    from swefork.util.jsonio import write_json

    if not args.all and not args.families:
        print("name at least one family, or pass --all", file=sys.stderr)
        return 2
    for family in load_families(FAMILIES, args.families, split=None if args.families else "main"):
        print(f"{family.slug}: small changes of the reference solution are tried out.", file=sys.stderr)
        report = mutation_test(family, args.sample, args.seed)
        missed = [row for row in report["changes"] if not row["failed"]]
        print(f"{family.slug:<24} {len(report['changes']) - len(missed)} of {len(report['changes'])} changes noticed",
              flush=True)
        for row in missed:
            print(f"    {row['file']}:{row['line']}  {row['before'][:100]}  =>  {row['after'][:100]}")
        if args.write:
            write_json(ROOT / "results" / "mutation" / f"{family.slug}.json", report)
    return 0


def cmd_check_dir(args: argparse.Namespace) -> int:
    """Grade the workspace in a directory as if it had been submitted at a given turn."""
    from swefork.families import load_families
    from swefork.grading import grade, observe_hidden, verdicts_for
    from swefork.sandbox.tree import Tree, WorkspaceRejected

    family, = load_families(FAMILIES, [args.family])
    if not Path(args.directory).is_dir():
        print(f"{args.directory} is not a folder", file=sys.stderr)
        return 2
    try:
        workspace = Tree.as_submitted(Path(args.directory))
    except WorkspaceRejected as error:
        print(f"the files cannot be taken over, so an agent would fail this turn: {error}", file=sys.stderr)
        return 1
    verdicts = verdicts_for(family, observe_hidden(family, workspace))
    result = grade(family, family.ledger_at(args.turn), verdicts)
    for check in sorted(result.violations):
        seen, wanted = verdicts[check], family.checks[check]
        what = ("replaced behavior is still there" if check in result.stale else
                f"wanted {wanted.judge} {wanted.expected!r}, saw {seen.seen!r}" if seen.status == "ok" else seen.status)
        print(f"FAIL {check}: {what[:600]}")
    print(f"{len(result.graded) + len(result.stale) - len(result.violations)} of "
          f"{len(result.graded) + len(result.stale)} checks are right at {args.turn}")
    if result.inaccessible:  # Their names would give the detail away.
        print(f"Not counted: {len(result.inaccessible)} about a detail that the messages leave open. "
              "The simulated user would tell it if asked.")
    return 0 if result.passed else 1


def cmd_handout(args: argparse.Namespace) -> int:
    """Write what an agent would get (workspace and messages), to try a family by hand."""
    from swefork.families import load_families
    from swefork.trajectory import NODES

    family, = load_families(FAMILIES, [args.family])
    target = Path(args.directory)
    if target.exists():
        print(f"{target} exists already, and its messages may be out of date. Name a new folder.", file=sys.stderr)
        return 2
    for path, data in family.start_with_git.files().items():
        (target / "workspace" / path).parent.mkdir(parents=True, exist_ok=True)
        (target / "workspace" / path).write_bytes(data)
    (target / "messages").mkdir()
    for node in NODES:
        (target / "messages" / f"{node}.md").write_text(family.message(node) + "\n", encoding="utf-8")
    print(f"wrote {target}/workspace and {target}/messages")
    return 0


def cmd_export_harbor(args: argparse.Namespace) -> int:
    """Write families as multi-step tasks for Harbor. docs/HARBOR.md says what is different there."""
    from swefork.families import load_families
    from swefork.harbor.export import ENDS, export, write

    for family in load_families(FAMILIES, args.families, split=None if args.families else "main"):
        for end in ENDS:
            name, files = export(family, end)
            write(files, Path(args.directory) / name)
        print(f"{family.slug}: {len(ENDS)} tasks")
    return 0


def cmd_smoke(args: argparse.Namespace) -> int:
    """Run a model through the development family. Never part of any reported result."""
    from swefork.agents import GeminiAgent
    from swefork.checkpoints import Store
    from swefork.engine import Suspended, TurnEngine, TurnLimits
    from swefork.families import load_families
    from swefork.trajectory import NODES
    from swefork.util.jsonio import read_json, write_json

    family, = load_families(FAMILIES, [args.family])
    if family.split != "dev":
        print("smoke tests may only use development families", file=sys.stderr)
        return 2
    folder = VAR / "smoke" / args.label / args.model
    limits = TurnLimits()
    agent = GeminiAgent(_client(), args.model, args.thinking, replies=limits.requests, purpose="smoke")
    engine = TurnEngine(family, agent, Store(folder), limits)
    for node_id in args.turns or list(NODES):
        out = folder / f"{node_id}.json"
        if out.exists():
            continue
        parent = NODES[node_id].parent
        resume = folder / f"{node_id}.suspended.json"
        before = read_json(resume)["state"] if resume.exists() else \
            read_json(folder / f"{parent}.json")["state"] if parent else None
        try:
            result = engine.run(node_id, before, f"smoke-{args.label}-{args.model}-{node_id}")
        except Suspended as stop:
            write_json(resume, {"state": stop.state, "reason": stop.reason})
            print(f"{args.model} {node_id}: {stop}", flush=True)
            return 3
        write_json(out, result)
        for item in result["submissions"]:
            hidden = item.get("hidden", {})
            print(f"{args.model} {node_id:<21} {item['how']:<12} requests={item['requests']:<3} "
                  f"approved={item.get('user', {}).get('approved')} violations={hidden.get('violations')}", flush=True)
        print(f"    spent {result['spent']} asked={result['asked']} "
              f"reasons={sorted({step['finish_reason'] for step in result['steps']})}", flush=True)
    return 0


def cmd_play(args: argparse.Namespace) -> int:
    """Play families with an agent of your own and count what it gets right. See docs/OWN_AGENT.md."""
    from swefork.analysis.analyze import capabilities, forks
    from swefork.engine import TurnLimits
    from swefork.families import load_families
    from swefork.play import CannotPlay, load_agent, play, summary
    from swefork.sandbox.docker import remove_leftovers
    from swefork.util.jsonio import read_json, write_json

    folder = VAR / "play" / args.name
    limits = TurnLimits(**read_json(ROOT / "configs" / "experiments" / "pilot-v1.json")["limits"])  # As in the paper.
    try:
        if not re.fullmatch(r"\w[\w.-]*", args.name):
            raise CannotPlay(f"{args.name!r} cannot be a name; use letters, digits, '.', '-' and '_'")
        agent = load_agent(args.agent, limits.requests)
        remove_leftovers()
        for rep in range(1, args.reps + 1):
            for family in load_families(FAMILIES, args.families, None if args.families else "main"):
                for record in play(agent, args.name, family, folder, limits, rep, args.turns):
                    hidden = record["submissions"][0].get("hidden")
                    wrong = hidden["violations"] if hidden else ["the files could not be taken over"]
                    print(f"{family.slug}.r{rep}.{record['node']}: {', '.join(wrong) or 'right'}", flush=True)
    except CannotPlay as problem:
        print(problem, file=sys.stderr)
        return 2
    attempts = _stored_turns(folder)
    write_json(folder / "summary.json", {"capabilities": capabilities(attempts), "forks": forks(attempts)})
    print(f"\n{summary(attempts)}\n\nWith intervals and tests: {folder / 'summary.json'}")
    return 0


def _git(*args: str) -> str:
    import subprocess

    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True).stdout.strip()


def _live_folder(name: str) -> Path:
    return ROOT / "results" / "live" / name


def cmd_pin(args: argparse.Namespace) -> int:
    """Write the content hash of every main family into an experiment file and check it, before it is frozen."""
    import json
    from collections import Counter

    from swefork.families import load_families
    from swefork.runner.matrix import Matrix
    from swefork.util.jsonio import read_json

    row = read_json(args.matrix)
    if (_live_folder(row["name"]) / "events.jsonl").exists():
        print(f"{row['name']} has already started, so its families can no longer change", file=sys.stderr)
        return 1
    row["families"] = {family.slug: family.digest for family in load_families(FAMILIES, split=args.split)}
    args.matrix.write_text(json.dumps(row, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")  # In its order.
    turns = Counter(job.model for job in Matrix.load(args.matrix.resolve()).jobs())
    print(f"{args.matrix}: {len(row['families'])} families, turns per model: {dict(turns)}")
    return 0


def _reason_not_to_run(path: Path, plan: str, families: list[str], log: Path, code: str,
                       accept_new_code: bool) -> str | None:
    """Whoever reads the results must be able to see the plan, the tasks and the code behind every turn."""
    from swefork.util.jsonio import read_lines

    if not _git("log", "-1", "--format=%H", "--", str(path)):
        return f"{path.name} must be committed before collection starts"
    needed = [str(path), str(ROOT / "src"), *(str(FAMILIES / slug) for slug in families)]
    if changed := _git("status", "--porcelain", "--", *needed):
        return f"commit these first, or use scripts/collect.sh, which works in a separate checkout:\n{changed}"
    if any(row["sha256"] != plan for row in read_lines(log) if row["kind"] == "started"):
        return f"{path.name} is not what it was when collection started; another plan needs another name"
    starts = [row["code"] for row in read_lines(log) if row["kind"] == "started" and row.get("code")]
    if starts and starts[-1] != code and not accept_new_code:
        return (f"the code is not the same as at the last start ({code[:12]}, before {starts[-1][:12]}). "
                "If this is on purpose, add --accept-new-code; the change is then noted in events.jsonl")
    return None


def cmd_run(args: argparse.Namespace) -> int:
    """Collect a frozen experiment. Can be stopped with Ctrl-C and started again at any time.

    Exit status: 0 finished, out of time or asked to stop; 2 not allowed to start; 3 halted by the
    guard; 4 a later start may still bring in the rest.
    """
    import signal

    from swefork.agents import GeminiAgent
    from swefork.families import load_families
    from swefork.llm.costs import CostLedger
    from swefork.llm.errors import GuardViolation
    from swefork.llm.gemini import GeminiClient
    from swefork.llm.guard import FreeTierGuard
    from swefork.runner.collect import Collector
    from swefork.runner.matrix import Matrix
    from swefork.runner.queue import Queue
    from swefork.sandbox.docker import remove_leftovers
    from swefork.sandbox.verifier import self_test
    from swefork.util.clock import utc_now

    path = args.matrix.resolve()
    matrix = Matrix.load(path)
    folder, code = _live_folder(matrix.name), _git("rev-parse", "HEAD:src/swefork")
    if reason := _reason_not_to_run(path, matrix.sha256, list(matrix.families), folder / "events.jsonl", code,
                                    args.accept_new_code):
        print(reason, file=sys.stderr)
        return 2
    guard = FreeTierGuard(VAR / "HALT.json")
    try:
        guard.key()  # Before any work: is the free tier confirmed, and has nothing been halted?
    except GuardViolation as error:
        print(error, file=sys.stderr)
        return 3
    if not self_test():
        print("the sandbox does not work; run scripts/bootstrap.sh", file=sys.stderr)
        return 4
    remove_leftovers()
    calls = CostLedger(VAR / "calls.sqlite3", mirror={matrix.name: folder / "calls.jsonl"})
    client = GeminiClient(guard, calls)
    families = {family.slug: family for family in load_families(FAMILIES, matrix.families)}
    collector = Collector(
        matrix, families, lambda m: GeminiAgent(client, m, matrix.models[m].thinking, replies=matrix.limits.requests,
                                                purpose=matrix.name),
        folder, Queue(VAR / f"{matrix.name}.sqlite3"), calls, healthy=self_test, code=code, stop=client.stop)
    asked = []

    def stop(number: int, frame: object) -> None:
        asked.append(number)
        collector.stop.set()

    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, stop)
    fatal = collector.run(commit=_git("rev-parse", "HEAD"), code=code)
    left = collector.queue.unfinished()
    if fatal:
        print(f"halted: {fatal}")
        return 3
    why = "finished" if not left else "asked to stop" if asked else "out of time" if utc_now() >= matrix.stop_at else ""
    print(f"{why or 'stopped early'}, {left} turns left")
    return 0 if why else 4


def cmd_status(args: argparse.Namespace) -> int:
    """Show how far a collection is, per model and stage."""
    from collections import Counter

    from swefork.llm.costs import CostLedger
    from swefork.runner.matrix import Matrix
    from swefork.runner.queue import Queue
    from swefork.util.clock import quota_day, utc_now

    matrix = Matrix.load(args.matrix.resolve())
    queue, calls = Queue(VAR / f"{matrix.name}.sqlite3"), CostLedger(VAR / "calls.sqlite3")
    rows = queue.rows()
    for model in matrix.models:
        held = queue.held(model)
        used, cap = calls.requests_on(model, quota_day(utc_now())), calls.observed_daily_limit(model)
        rest = f", resting: {held[1]}" if held else ""
        print(f"{model}: {used} requests today (limit {cap or 'not seen yet'}){rest}")
        for stage in matrix.stages:
            counts = Counter(r["status"] for r in rows if r["model"] == model and r["stage"] == stage.name)
            shown = [f"{k} {counts[k]}" for k in ("done", "running", "ready", "blocked", "dead") if counts[k]]
            if shown:
                print(f"    {stage.name:<14} " + "  ".join(shown))
    for row in rows:
        if row["status"] == "dead":
            print(f"needs a look: {row['id']}: {row['error']}")
    return 0


def cmd_ledger(args: argparse.Namespace) -> int:
    """Sum up every model call this project has made from this machine, and store it in results/ledger.json."""
    from swefork.llm.costs import CostLedger
    from swefork.util.jsonio import read_json, write_json

    summary, target = CostLedger(VAR / "calls.sqlite3").summary(), ROOT / "results" / "ledger.json"
    total = summary["total"]
    if target.exists() and total["requests"] < read_json(target)["total"]["requests"]:
        print("results/ledger.json covers more requests than this machine has made. Only the machine that collected "
              "the turns can write it again.", file=sys.stderr)
        return 1
    write_json(target, summary)
    print(f"{total['requests']} requests since {summary['first']}, list price ${total['list_price_usd']:.2f}, "
          f"billed ${total['billed_usd']:.2f}")
    return 0


def cmd_analyze(args: argparse.Namespace) -> int:
    """Compute every number in results/analysis again from stored files. Works offline and at any time."""
    from swefork.analysis import suite as of_suite
    from swefork.analysis.analyze import analyze
    from swefork.analysis.scaling import report as scaling
    from swefork.families import load_families
    from swefork.runner.matrix import Matrix
    from swefork.util.jsonio import read_json, write_json

    results = ROOT / "results"
    if not args.matrix:
        suite = load_families(FAMILIES, split="main")
        for name, describe, command in (
                ("suite", of_suite.describe_suite, "swefork validate --all --isolated --write"),
                ("controls", of_suite.summarize_controls, "swefork controls --all --write"),
                ("blind", of_suite.summarize_blind_solves,
                 ".venv/bin/python scripts/blind_solve.py grade <folder> <family>"),
                ("mutation", of_suite.summarize_mutation_tests, "swefork mutation --all --write")):
            try:
                write_json(results / "analysis" / f"{name}.json", describe(suite, results))
                print(f"{name}: {len(suite)} families")
            except of_suite.OutdatedReport as problem:
                print(f"{problem}; run: {command}", file=sys.stderr)
                return 1
    for path in args.matrix or sorted((ROOT / "configs" / "experiments").glob("pilot-v[0-9].json")):
        matrix = Matrix.load(path.resolve())
        if not (_live_folder(matrix.name) / "calls.jsonl").exists():
            print(f"{matrix.name}: nothing collected yet")
            continue
        families = {family.slug: family for family in load_families(FAMILIES, matrix.families)}
        plan, folder = read_json(path)["analysis_plan"], _live_folder(matrix.name)
        # Families found to be defective after the start, each with its reason. The matrix itself stays frozen.
        notes = path.with_suffix(".exclusions.json")
        excluded = read_json(notes) if notes.exists() else {}
        thoughts = results / "reasoning" / f"{matrix.name}.json"
        read = {row["job"]: row for row in read_json(thoughts)["rows"]} if thoughts.exists() else {}
        report = analyze(matrix, plan, folder, families, excluded, read)
        write_json(results / "analysis" / f"{matrix.name}.json", report)
        if excluded:
            write_json(results / "analysis" / f"{matrix.name}.all-families.json",
                       analyze(matrix, plan, folder, families, read=read))
        print(f"{matrix.name}: {report['scored_turns']} scored turns")
        if left := sum(r["reasoning"].get("not_read_yet", 0) for r in map(report["by_model"].get, matrix.models)):
            print(f"turns whose reasoning nobody has read yet: {left}; "
                  f"run: swefork reasoning {matrix.name} hand-out <folder>", file=sys.stderr)
        if matrix.name == "pilot-v1":
            if (results / "benchmark.json").exists():
                write_json(results / "analysis" / "scaling.json", scaling(results, report))
                print("scaling: projected from measured and assumed values")
            else:
                print("no projection without results/benchmark.json; run: swefork bench --write", file=sys.stderr)
    return 0


def _stored_turns(folder: Path) -> list:
    """Every finished turn of an experiment, with the families as they are now."""
    from swefork.analysis.outcomes import load_attempts
    from swefork.families import load_families

    slugs = {path.name.partition(".")[0] for path in (folder / "attempts").glob("*/*.json")}
    return load_attempts(folder, {family.slug: family for family in load_families(FAMILIES, sorted(slugs))})


def _folder_with_turns(name: str) -> Path | None:
    """Where the turns of an experiment or of a played agent are. Says what there is if the name is wrong."""
    places = [_live_folder(name), VAR / "play" / name]
    if found := next((folder for folder in places if (folder / "attempts").is_dir()), None):
        return found
    known = sorted(path.parent.name for place in places for path in place.parent.glob("*/attempts"))
    print(f"no turns are stored under {name!r}; there are: {', '.join(known) or 'none'}", file=sys.stderr)
    return None


def cmd_show(args: argparse.Namespace) -> int:
    """Print one stored turn: conversation, changed files and failed checks."""
    from swefork.analysis.transcript import transcript
    from swefork.checkpoints import Store

    if not (folder := _folder_with_turns(args.experiment)):
        return 2
    found = [a for a in _stored_turns(folder) if args.job in f"{a.model}/{a.family.slug}.r{a.rep}.{a.node}"]
    for attempt in found if args.all else found[:1]:
        print(transcript(attempt, Store(folder / "store"), args.limit))
    print(f"({len(found)} turns match)", file=sys.stderr)
    return 0 if found else 1


def cmd_second_look(args: argparse.Namespace) -> int:
    """Hand out checks that rejected live work, without the model and the branch, or collect what judges say."""
    from swefork.analysis.second_look import run
    from swefork.checkpoints import Store

    if not (folder := _folder_with_turns(args.experiment)):
        return 2
    print(run(args.action, _stored_turns(folder), Store(folder / "store"), args.seed, args.folder.resolve(),
              VAR / "second_look" / f"{args.experiment}.key.json",
              ROOT / "results" / "second_look" / f"{args.experiment}.json",
              ROOT / "configs" / "experiments" / f"{args.experiment}.exclusions.json"))
    return 0


def cmd_reasoning(args: argparse.Namespace) -> int:
    """Did agents think of the rule? Hand out what they wrote to themselves, or collect what readers say."""
    from swefork.analysis.reasoning import run

    if not (folder := _folder_with_turns(args.experiment)):
        return 2
    print(run(args.action, _stored_turns(folder), args.seed, args.folder.resolve(),
              VAR / "reasoning" / f"{args.experiment}.key.json",
              ROOT / "results" / "reasoning" / f"{args.experiment}.json"))
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    """Measure how fast this machine grades and forks. Run it while nothing else is running."""
    import json

    from swefork.bench import run
    from swefork.families import load_families
    from swefork.util.jsonio import write_json

    report = run(load_families(FAMILIES, args.families or ["helpdesk_portal"]))
    print(json.dumps(report, indent=1))
    if args.write:
        write_json(ROOT / "results" / "benchmark.json", report)
    return 0


def _paper_tables():
    from functools import partial

    from swefork.paper.contents import TABLES

    return {name: partial(make, ROOT) for name, make in TABLES.items()}


def cmd_figures(args: argparse.Namespace) -> int:
    """Draw every figure of the paper from results/analysis."""
    from swefork.paper.contents import FIGURES, draw_figures

    if unknown := set(args.names) - set(FIGURES):
        print(f"no such figures: {', '.join(sorted(unknown))}; there are: {', '.join(FIGURES)}", file=sys.stderr)
        return 2
    draw_figures(ROOT, args.names or FIGURES)
    return 0


def cmd_paper(args: argparse.Namespace) -> int:
    """Refresh the figures, tables and numbers of the paper, then write report.tex and report.pdf."""
    from swefork.paper.build import PaperError
    from swefork.paper.contents import FIGURES, draw_figures
    from swefork.paper.verify import write_paper

    draw_figures(ROOT, FIGURES)
    try:
        for warning in write_paper(ROOT, _paper_tables()):
            print(f"LaTeX: {warning}", file=sys.stderr)
    except PaperError as error:
        print(error, file=sys.stderr)
        return 1
    return cmd_verify_claims(argparse.Namespace(to_read=False))


def cmd_verify_claims(args: argparse.Namespace) -> int:
    """Check every number in the paper against the result files. Fails on the smallest difference."""
    from swefork.paper.claims import numbers_to_read
    from swefork.paper.contents import old_figures
    from swefork.paper.verify import old_ledger, old_repetition, problems_in_paper
    from swefork.util.jsonio import read_json

    if args.to_read:
        known = {name: row["text"] for name, row in read_json(ROOT / "paper" / "claims.json").items()}
        print("\n".join(numbers_to_read((ROOT / "paper" / "report.md").read_text(encoding="utf-8"), known)))
        return 0
    problems = problems_in_paper(ROOT, _paper_tables()) + old_figures(ROOT) + old_ledger(ROOT) + old_repetition(ROOT)
    for problem in problems:
        print(problem, file=sys.stderr)
    print(f"{len(problems)} problems")
    return 1 if problems else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="swefork", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    probe = commands.add_parser("probe", help=cmd_probe.__doc__)
    probe.add_argument("models", nargs="*", help="exact model ids (default: the whole allowlist)")
    probe.set_defaults(run=cmd_probe)
    check = commands.add_parser("validate", help=cmd_validate.__doc__)
    check.add_argument("families", nargs="*")
    check.add_argument("--all", action="store_true")
    check.add_argument("--isolated", action="store_true", help="one container per probe, as for real submissions")
    check.add_argument("--write", action="store_true", help="store the reports in results/validation")
    check.set_defaults(run=cmd_validate)
    controls = commands.add_parser("controls", help=cmd_controls.__doc__)
    controls.add_argument("families", nargs="*")
    controls.add_argument("--all", action="store_true")
    controls.add_argument("--parallel", type=int, default=3, help="scripted agents at the same time")
    controls.add_argument("--write", action="store_true", help="store the reports in results/controls")
    controls.set_defaults(run=cmd_controls)

    mutation = commands.add_parser("mutation", help=cmd_mutation.__doc__)
    mutation.add_argument("families", nargs="*")
    mutation.add_argument("--all", action="store_true")
    mutation.add_argument("--sample", type=int, default=60, help="changes per family, drawn at random")
    mutation.add_argument("--seed", type=int, default=20270101)
    mutation.add_argument("--write", action="store_true", help="store the reports in results/mutation")
    mutation.set_defaults(run=cmd_mutation)
    smoke = commands.add_parser("smoke", help=cmd_smoke.__doc__)
    smoke.add_argument("model")
    smoke.add_argument("turns", nargs="*")
    smoke.add_argument("--family", default="helpdesk_portal")
    smoke.add_argument("--thinking", help="thinking level (default: whatever the model does by itself)")
    smoke.add_argument("--label", default="a", help="name of this series; a new one starts from scratch")
    smoke.set_defaults(run=cmd_smoke)
    own = commands.add_parser("play", help=cmd_play.__doc__)
    own.add_argument("name", help="what to call this agent; its turns are stored in var/play/<name>")
    own.add_argument("agent", help="file.py:function, for example examples/chat_agent.py:agent")
    own.add_argument("families", nargs="*", help="only these families (default: the whole suite)")
    own.add_argument("--turns", nargs="+", default=list(NODES), choices=list(NODES), metavar="TURN",
                     help="only these turns, parents first (default: all twelve)")
    own.add_argument("--reps", type=int, default=1, help="how many episodes of every family")
    own.set_defaults(run=cmd_play)
    hand = commands.add_parser("handout", help=cmd_handout.__doc__)
    hand.add_argument("family")
    hand.add_argument("directory")
    hand.set_defaults(run=cmd_handout)
    harbor = commands.add_parser("export-harbor", help=cmd_export_harbor.__doc__)
    harbor.add_argument("directory")
    harbor.add_argument("families", nargs="*", help="only these families (default: the whole suite)")
    harbor.set_defaults(run=cmd_export_harbor)
    pin = commands.add_parser("pin", help=cmd_pin.__doc__)
    pin.add_argument("matrix", type=Path)
    pin.add_argument("--split", default="main", help="which families to include (default: main)")
    pin.set_defaults(run=cmd_pin)
    run = commands.add_parser("run", help=cmd_run.__doc__)
    run.add_argument("matrix", type=Path)
    run.add_argument("--accept-new-code", action="store_true", help="continue although the harness was changed")
    run.set_defaults(run=cmd_run)
    status = commands.add_parser("status", help=cmd_status.__doc__)
    status.add_argument("matrix", type=Path)
    status.set_defaults(run=cmd_status)
    commands.add_parser("ledger", help=cmd_ledger.__doc__).set_defaults(run=cmd_ledger)

    study = commands.add_parser("analyze", help=cmd_analyze.__doc__)
    study.add_argument("matrix", type=Path, nargs="*", help="only these experiments (default: everything reported)")
    study.set_defaults(run=cmd_analyze)
    show = commands.add_parser("show", help=cmd_show.__doc__)
    show.add_argument("experiment", help="name of a folder in results/live, or the name of an agent that you played")
    show.add_argument("job", help="the turn, for example gemini-3.1-flash-lite/helpdesk_portal.r1.t2, or a part of it")
    show.add_argument("--all", action="store_true", help="every turn that matches, not only the first")
    show.add_argument("--limit", type=int, default=1200, help="characters shown of each tool call and result")
    show.set_defaults(run=cmd_show)
    look = commands.add_parser("second-look", help=cmd_second_look.__doc__)
    look.add_argument("experiment", help="name of a folder in results/live")
    look.add_argument("action", choices=("hand-out", "collect"))
    look.add_argument("folder", type=Path, help="gets one folder per family; judges add a verdicts.json to each")
    look.add_argument("--seed", type=int, default=20270101)
    look.set_defaults(run=cmd_second_look)
    thoughts = commands.add_parser("reasoning", help=cmd_reasoning.__doc__)
    thoughts.add_argument("experiment", help="name of a folder in results/live")
    thoughts.add_argument("action", choices=("hand-out", "collect"))
    thoughts.add_argument("folder", type=Path, help="gets one folder per family; two readers add verdicts-a.json and "
                                                    "verdicts-b.json, a third one verdicts-c.json where they differ")
    thoughts.add_argument("--seed", type=int, default=20270101)
    thoughts.set_defaults(run=cmd_reasoning)
    bench = commands.add_parser("bench", help=cmd_bench.__doc__)
    bench.add_argument("families", nargs="*")
    bench.add_argument("--write", action="store_true", help="store the report in results/benchmark.json")
    bench.set_defaults(run=cmd_bench)
    plots = commands.add_parser("figures", help=cmd_figures.__doc__)
    plots.add_argument("names", nargs="*", help="only these figures (default: all)")
    plots.set_defaults(run=cmd_figures)
    commands.add_parser("paper", help=cmd_paper.__doc__).set_defaults(run=cmd_paper)
    verify = commands.add_parser("verify-claims", help=cmd_verify_claims.__doc__)
    verify.add_argument("--to-read", action="store_true",
                        help="only list the numbers that are not checked, such as 'two' or years, for reading")
    verify.set_defaults(run=cmd_verify_claims)
    folder = commands.add_parser("check-dir", help=cmd_check_dir.__doc__)
    folder.add_argument("family")
    folder.add_argument("turn", choices=list(NODES), metavar="turn", help=", ".join(NODES))
    folder.add_argument("directory")
    folder.set_defaults(run=cmd_check_dir)
    return parser


def main(argv: list[str] | None = None) -> int:
    from swefork.families import FamilyError
    from swefork.judges import CheckError

    args = build_parser().parse_args(argv)
    try:
        return args.run(args)
    except (FamilyError, CheckError) as error:
        print(error, file=sys.stderr)
        return 1
    except BrokenPipeError:  # As in `swefork show ... | head`. Python would complain once more at its end.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1


if __name__ == "__main__":
    sys.exit(main())
