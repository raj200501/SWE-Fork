"""Command line entry point: ``swefork <command>``."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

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
        report = validate(family, isolated=args.isolated)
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


def cmd_check_dir(args: argparse.Namespace) -> int:
    """Grade the workspace in a directory as if it had been submitted at a given turn."""
    from swefork.families import load_families
    from swefork.grading import grade, observe_hidden, verdicts_for
    from swefork.sandbox.tree import Tree

    family, = load_families(FAMILIES, [args.family])
    verdicts = verdicts_for(family, observe_hidden(family, Tree.from_directory(Path(args.directory))))
    result = grade(family, family.ledger_at(args.turn), verdicts)
    for check in sorted(result.violations):
        seen = verdicts[check]
        what = "replaced behavior is still there" if check in result.stale else f"{seen.status}, saw {seen.seen!r}"
        print(f"FAIL {check}: {what[:600]}")
    for check, ok in result.inaccessible.items():
        print(f"(not disclosed, not counted) {check}: {'matches' if ok else 'differs'}")
    print(f"{len(result.graded) + len(result.stale) - len(result.violations)} of "
          f"{len(result.graded) + len(result.stale)} checks are right at {args.turn}")
    return 0 if result.passed else 1


def cmd_handout(args: argparse.Namespace) -> int:
    """Write what an agent would get (workspace and messages), to try a family by hand."""
    from swefork.families import load_families
    from swefork.trajectory import NODES

    family, = load_families(FAMILIES, [args.family])
    target = Path(args.directory)
    target.mkdir(parents=True)
    for path, data in family.start.files().items():
        (target / "workspace" / path).parent.mkdir(parents=True, exist_ok=True)
        (target / "workspace" / path).write_bytes(data)
    (target / "messages").mkdir()
    for node in NODES:
        (target / "messages" / f"{node}.md").write_text(family.message(node) + "\n", encoding="utf-8")
    print(f"wrote {target}/workspace and {target}/messages")
    return 0


def cmd_smoke(args: argparse.Namespace) -> int:
    """Run a model through the development family. Never part of any reported result."""
    from swefork.agents import GeminiAgent
    from swefork.checkpoints import Store
    from swefork.engine import Suspended, TurnEngine
    from swefork.families import load_families
    from swefork.trajectory import NODES
    from swefork.util.jsonio import read_json, write_json

    family, = load_families(FAMILIES, [args.family])
    if family.split != "dev":
        print("smoke tests may only use development families", file=sys.stderr)
        return 2
    folder = VAR / "smoke" / args.label / args.model
    engine = TurnEngine(family, GeminiAgent(_client(), args.model, args.thinking, purpose="smoke"), Store(folder))
    for node_id in args.turns or [node for node in NODES]:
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
    smoke = commands.add_parser("smoke", help=cmd_smoke.__doc__)
    smoke.add_argument("model")
    smoke.add_argument("turns", nargs="*")
    smoke.add_argument("--family", default="helpdesk_portal")
    smoke.add_argument("--thinking", help="thinking level (default: whatever the model does by itself)")
    smoke.add_argument("--label", default="a", help="name of this series; a new one starts from scratch")
    smoke.set_defaults(run=cmd_smoke)
    hand = commands.add_parser("handout", help=cmd_handout.__doc__)
    hand.add_argument("family")
    hand.add_argument("directory")
    hand.set_defaults(run=cmd_handout)
    folder = commands.add_parser("check-dir", help=cmd_check_dir.__doc__)
    folder.add_argument("family")
    folder.add_argument("turn")
    folder.add_argument("directory")
    folder.set_defaults(run=cmd_check_dir)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
