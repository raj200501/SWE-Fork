#!/bin/bash
# What GitHub checks after a push, as one script, so that it can also run before the push.
#   scripts/ci.sh unit           key scan, lint, unit tests, and the numbers of the paper
#   scripts/ci.sh containers     the tests that start real containers
#   scripts/ci.sh push [COMMIT]  both at the same time, each on a clean copy of the commit and in a new environment.
#                                The hook .githooks/pre-push does this for everything that is to go to main.
set -euo pipefail
cd "$(dirname "$0")/.."

again() {  # For everything that needs the network: five tries in about four minutes.
  local pause
  for pause in 5 20 60 120; do
    "$@" && return
    echo "This failed. Once more in $pause seconds: $*" >&2
    sleep "$pause"
  done
  "$@"
}

tests() {  # On GitHub, a test that fails gets a second try, which the log shows. Before a push it does not.
  pytest -q "$@" && return
  [ -n "${GITHUB_ACTIONS:-}" ] || return 1
  echo "Once more, only what has failed:"
  pytest -q --last-failed --last-failed-no-failures none "$@"
}

unit() {
  python3 -I scripts/keyscan.py --tracked
  if ! command -v pandoc > /dev/null; then
    [ -n "${GITHUB_ACTIONS:-}" ] || { echo "Please install pandoc 3.1.3, the version of Ubuntu 24.04." >&2; return 1; }
    again sudo sh -c 'apt-get update -qq; apt-get install -y -qq pandoc'
  fi
  again pip install --quiet -c constraints.txt -e '.[dev,analysis,traces]'
  ruff check src tests examples scripts recount
  tests -n auto tests/unit
  if [ -f paper/report.md ]; then
    swefork verify-claims     # Every number in the paper follows from a result file.
    python3 recount/check.py  # Programs that share no code with the analysis count the same numbers.
  fi
}

containers() {
  docker version > /dev/null
  again pip install --quiet -c constraints.txt -e '.[dev]'
  again python3 -c 'from swefork.sandbox.docker import *; ensure_image(AGENT_IMAGE); ensure_image(VERIFIER_IMAGE)'
  tests tests/docker
}

job() {  # PART COMMIT FOLDER: what a job on GitHub does, with nothing of this machine but its programs.
  local python=.venv/bin/python
  [ -x "$python" ] || python=python3.12
  git init -q "$3/repo"
  git -C "$3/repo" fetch -q --depth 1 "file://$PWD" "$2"
  git -C "$3/repo" checkout -q FETCH_HEAD
  "$python" -m venv "$3/env"
  mkdir "$3/home"
  PIP_CACHE_DIR="${PIP_CACHE_DIR:-$HOME/.cache/pip}" DOCKER_CONFIG="${DOCKER_CONFIG:-$HOME/.docker}" \
    HOME="$3/home" PATH="$3/env/bin:$PATH" bash "$3/repo/scripts/ci.sh" "$1"
}

push() {
  local commit content folder skip=results/live/
  # A hook inherits variables that point Git to this repository. In the copies they would do harm.
  unset $(git rev-parse --local-env-vars)
  commit=$(git rev-parse --verify "${1:-HEAD}^{commit}")
  # The stored turns of live runs come in many small commits. Only the finished paper depends on them.
  if git cat-file -e "$commit:paper/report.md" 2> /dev/null; then skip=nothing; fi
  content=$(git ls-tree -r "$commit" | grep -v $'\t'"$skip" | sha256sum | cut -c1-20)
  if [ -e "var/checked/$content" ]; then return; fi

  echo "Checking $(git log -1 --format='%h (%s)' "$commit") before it goes to GitHub. This takes some minutes."
  folder=$(mktemp -d)
  set -m  # Each of the two parts is a group of processes, which can be stopped as a whole.
  trap "kill -- \$(jobs -p | sed 's/^/-/') 2> /dev/null || :; wait || :
        rm -rf '$folder' 2> /dev/null || { sleep 2; rm -rf '$folder'; }" EXIT
  { job unit "$commit" "$folder/unit" 2>&1 | sed -u 's/^/unit: /'; } &
  { job containers "$commit" "$folder/containers" 2>&1 | sed -u 's/^/containers: /'; } &
  wait -n  # If the first part to end has failed, the other one is stopped.
  wait -n
  mkdir -p var/checked
  touch "var/checked/$content"
}

case "${1:-}" in
  unit | containers | push) "$@" ;;
  *) sed -n '2,6s/^# \{0,1\}//p' "$0" >&2; exit 2 ;;
esac
