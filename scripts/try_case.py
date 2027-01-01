#!/usr/bin/env python3
"""Run a check, or a script of your own, next to the work of one case of the second look.

    .venv/bin/python scripts/try_case.py <case folder> --probe NAME   one probe of the checks or of the simulated user
    .venv/bin/python scripts/try_case.py <case folder> [script.py]    a script, or what comes from standard input

Everything runs on a copy, in a container without a network, and nothing is written back. A script can import the work,
`probes` and `user_probes`, and can use load(module) and observe(function, *args) as the probes do.
"""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

from swefork.sandbox.docker import HARDENING, VERIFIER_IMAGE, ensure_image

OBSERVER = Path(__file__).resolve().parents[1] / "src" / "swefork" / "sandbox" / "observer.py"
ONE_PROBE = """
import pprint, probes
try: import user_probes
except ImportError: user_probes = probes
table = {{**user_probes.PROBES, **probes.PROBES}}
if {name!r} not in table: raise SystemExit("no such probe; there are: " + ", ".join(sorted(table)))
pprint.pp(observe(table[{name!r}]), width=110)
"""
START = ("cp -r /work /tmp/work && cd /tmp/work && export HOME=/tmp && printf '%s' \"$CODE\" > /tmp/try.py && "
         "PYTHONPATH=/tmp/work:/checks exec python -B /tmp/try.py")


def helpers() -> str:
    """`plain`, `observe` and `load` as in a real run, read as text because importing the observer starts it."""
    child = next(ast.literal_eval(node.value) for node in ast.parse(OBSERVER.read_text(encoding="utf-8")).body
                 if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "CHILD")
    names = "import builtins\nbuiltins.load, builtins.observe, builtins.plain = load, observe, plain\n"
    return child.partition("\nprobe, workspace, channel = ")[0] + f"\n{names}builtins.WORKSPACE = '/tmp/work'\n"


def main(case: str, *rest: str) -> int:
    work, checks = Path(case).resolve() / "work", Path(case).resolve().parent / "checks"
    if not (work.is_dir() and checks.is_dir()):
        sys.exit(f"{case} is no case of the second look")
    if rest[:1] == ("--probe",) and len(rest) == 2:
        code = ONE_PROBE.format(name=rest[1])
    else:
        code = Path(rest[0]).read_text(encoding="utf-8") if rest else sys.stdin.read()
    ensure_image(VERIFIER_IMAGE)
    command = ["docker", "run", "--rm", *HARDENING, "--pids-limit", "64", "--memory", "256m", "--cpus", "1",
               "--user", "1000:1000", "--tmpfs", "/tmp:rw,size=32m,mode=1777", "-v", f"{work}:/work:ro",
               "-v", f"{checks}:/checks:ro", "-e", f"CODE={helpers()}{code}", "--entrypoint", "sh", VERIFIER_IMAGE]
    return subprocess.run(["timeout", "60", *command, "-c", START], check=False, stdin=subprocess.DEVNULL).returncode


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(*sys.argv[1:]))
