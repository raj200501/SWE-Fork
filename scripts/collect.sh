#!/usr/bin/env bash
# Collect a frozen experiment from a checkout of its own, and start again after a crash.
#
# The checkout is made from the current commit at the first start and never follows later commits,
# so work can go on here without changing what is being measured. If the checkout is lost, for example with
# the machine, the next one is made from the commit of the last start. Results, queue and call ledger
# are those of this folder. To stop: kill -TERM the python process, or press Ctrl-C.
set -uo pipefail
cd "$(dirname "$0")/.."
matrix=${1:?usage: scripts/collect.sh configs/experiments/NAME.json [--accept-new-code]}
name=$(basename "$matrix" .json)
checkout=var/checkouts/$name

if [ ! -d "$checkout" ]; then
  commit=$(grep -s '"kind":"started"' "results/live/$name/events.jsonl" | tail -n 1 |
    grep -o '"commit":"[0-9a-f]*"' | cut -d '"' -f 4)
  if [ -z "$commit" ] || [[ " ${*:2} " == *" --accept-new-code "* ]]; then
    commit=HEAD
    if ! git diff --quiet HEAD -- src fixtures configs; then
      echo "These changes are not committed, so the checkout would not have them:" >&2
      git diff --stat HEAD -- src fixtures configs >&2
      exit 2
    fi
  fi
  git worktree prune  # Of checkouts whose folder is gone.
  git worktree add --detach "$checkout" "$commit" || exit 2
  mkdir -p "results/live/$name" "$checkout/results/live"
  rm -rf "${checkout:?}/results/live/$name"
  ln -s "$PWD/results/live/$name" "$checkout/results/live/$name"
  ln -s "$PWD/var" "$checkout/var"
fi

while true; do
  PYTHONPATH="$checkout/src" .venv/bin/python -m swefork.cli run "$checkout/$matrix" "${@:2}"
  code=$?
  case $code in
    0 | 2 | 3 | 130) exit $code ;;  # Done, not allowed to start, halted by the guard, or Ctrl-C.
    4) pause=1800 ;;                # Turns are left, or the sandbox fails. Something may need time or repair.
    *) pause=60 ;;
  esac
  echo "$(date -u +%FT%TZ) ended with status $code, next start in $pause seconds"
  sleep $pause
done
