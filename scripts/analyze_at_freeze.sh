#!/usr/bin/env bash
# Analyze an experiment once more with the code of the commit that froze its plan.
#
# The plan, the families and the results are the same, only the code is older. If both versions give the same tests,
# no later change of the code has influenced them. Writes results/analysis/NAME.at-freeze.json.
set -euo pipefail
cd "$(dirname "$0")/.."
plan=${1:?usage: scripts/analyze_at_freeze.sh configs/experiments/NAME.json}
name=$(basename "$plan" .json)
commit=$(git log -1 --format=%H -- "$plan")
checkout=$PWD/var/checkouts/$name.at-freeze

[ ! -e "$checkout" ] || { echo "$checkout exists already, remove it first: git worktree remove --force" >&2; exit 2; }
git worktree add --quiet --detach "$checkout" "$commit"
trap 'rm -f "${checkout:?}/results/live/${name:?}"; git worktree remove --force "$checkout"' EXIT
mkdir -p "$checkout/results/live"
rm -rf "${checkout:?}/results/live/${name:?}"  # What had been committed by then, in this checkout only.
ln -s "$PWD/results/live/$name" "$checkout/results/live/$name"
excluded=${plan%.json}.exclusions.json  # Families with a defect are found after the start.
[ ! -e "$excluded" ] || cp "$excluded" "$checkout/$excluded"

PYTHONPATH="$checkout/src" .venv/bin/python -m swefork.cli analyze "$checkout/$plan"
PYTHONPATH=src .venv/bin/python - "$checkout/results/analysis/$name.json" "$commit" "results/analysis/$name.at-freeze.json" <<'PY'
import sys
from pathlib import Path

from swefork.util.jsonio import read_json, write_json

then, commit, target = read_json(Path(sys.argv[1])), sys.argv[2], Path(sys.argv[3])
forks = then["by_model"]["all_confirmatory"]["forks"]
write_json(target, {"commit": commit, "forks": forks} | {
    key: then[key] for key in ("turns", "scored_turns", "excluded", "tests")})
print(f"{target}: forks and tests as the code of {commit[:7]} computes them")
PY
