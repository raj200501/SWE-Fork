"""A test may only start programs that GitHub's machine has, too. With any other one, it would only fail there."""
from __future__ import annotations

import os
import sys
from typing import Any

# All of them are on ubuntu-24.04, except for pandoc, which scripts/ci.sh installs there.
PROGRAMS = {"bash", "docker", "git", "pandoc", "sleep", os.path.basename(sys.executable)}


def only_known_programs(event: str, args: tuple[Any, ...]) -> None:
    if event == "subprocess.Popen" and (name := os.path.basename(os.fsdecode(args[0]))) not in PROGRAMS:
        raise FileNotFoundError(f"{name}: if GitHub's machine has this program, add it to PROGRAMS in {__file__}")


sys.addaudithook(only_known_programs)
