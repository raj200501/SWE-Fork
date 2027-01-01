"""Print the overview: python -m flagship data/flags.toml"""
import sys
from pathlib import Path

from flagship.flags import parse_flags
from flagship.overview import overview

if __name__ == "__main__":
    print(overview(parse_flags(Path(sys.argv[1]).read_text(encoding="utf-8"))))
