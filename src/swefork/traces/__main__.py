"""Command line: python -m swefork.traces agentlogs|dataclaw|sample|collect|audit|all"""
from __future__ import annotations

import argparse
from pathlib import Path

from swefork.traces import audit, sample
from swefork.traces.results import agentlogs_study, dataclaw_study
from swefork.util.jsonio import read_json, write_json

RESULTS = Path(__file__).resolve().parents[3] / "results" / "traces"
LABELS = RESULTS / "audit_labels.json"
STUDIES = {"agentlogs": agentlogs_study, "dataclaw": dataclaw_study}


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m swefork.traces", description="How often do people state standing "
                                     "rules to coding agents, and make exceptions later? Counts in two open corpora.")
    parser.add_argument("command", choices=(*STUDIES, "sample", "collect", "audit", "all"),
                        help="one corpus; only draw the audit sample; join the readers' answers in the work folder; "
                             "only the results of the audit, without any download; or both corpora, sample and audit")
    parser.add_argument("--work", type=Path, default=Path("var/traces"),
                        help="folder for downloads (4.5 GB) and for the audit sample, both never in the repository")
    arguments = parser.parse_args()
    found = {}
    for corpus in STUDIES if arguments.command in ("sample", "all") else STUDIES.keys() & {arguments.command}:
        result, found[corpus] = STUDIES[corpus](arguments.work / "data")
        if arguments.command != "sample":
            write_json(RESULTS / f"{corpus}.json", result)
            print(f"{corpus}: {(result.get('metadata_funnel') or result['funnel'])['equation']}")
    if len(found) == len(STUDIES):
        key = sample.write(found, arguments.work / "audit")
        if not audit.fits(read_json(LABELS), key):
            raise SystemExit(f"The sample is not the one that {LABELS.name} answers. It has to be judged again.")
        print(f"sample: {len(key['items'])} items, the same as in {LABELS.name}")
    if arguments.command == "collect":
        write_json(LABELS, audit.collect(arguments.work / "audit"))
    if arguments.command in ("collect", "audit", "all"):
        write_json(RESULTS / "audit.json", audit.analyse(read_json(LABELS)))
        print("audit: written")


if __name__ == "__main__":
    main()
