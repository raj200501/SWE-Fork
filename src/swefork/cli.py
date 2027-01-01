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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
