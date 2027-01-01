#!/usr/bin/env bash
# Collect a frozen experiment from a checkout of its own, and start again after a crash.
#
# The checkout is made from the current commit at the first start and never follows later commits,
# so work can go on here without changing what is being measured. Results, queue and call ledger
# are those of this folder. To stop: kill -TERM the python process, or press Ctrl-C.
set -uo pipefail
cd "$(dirname "$0")/.."
matrix=${1:?usage: scripts/collect.sh configs/experiments/NAME.json [--accept-new-code]}
name=$(basename "$matrix" .json)
checkout=var/checkouts/$name

if [ ! -d "$checkout" ]; then
  git worktree add --detach "$checkout" HEAD || exit 2
  mkdir -p "results/live/$name" "$checkout/results/live"
  rm -rf "${checkout:?}/results/live/$name"
  ln -s "$PWD/results/live/$name" "$checkout/results/live/$name"
  ln -s "$PWD/var" "$checkout/var"
fi

while true; do
  PYTHONPATH="$checkout/src" .venv/bin/python -m swefork.cli run "$checkout/$matrix" "${@:2}"
  code=$?
  case $code in
    0 | 1 | 2 | 130) exit $code ;;  # Done, halted by the guard, not allowed to start, or Ctrl-C.
    4) pause=1800 ;;                # Some turns could not be played. Something may need time or repair.
    *) pause=60 ;;
  esac
  echo "$(date -u +%FT%TZ) ended with status $code, next start in $pause seconds"
  sleep $pause
done
