#!/usr/bin/env bash
# Prepare a fresh machine: git hooks, virtual environment, Docker daemon and pinned images.
# Safe to run again at any time. Needs Python 3.12, uv and Docker. Prints no secrets.
set -euo pipefail
cd "$(dirname "$0")/.."

git config core.hooksPath .githooks          # The key scanner runs before every commit and push.
[ -d .venv ] || uv venv --quiet --python 3.12 .venv
uv pip install --quiet --python .venv/bin/python -c constraints.txt -e '.[dev,analysis,traces]'

if ! docker info >/dev/null 2>&1; then
  if [ "$(id -u)" -eq 0 ] && command -v dockerd >/dev/null; then
    setsid nohup dockerd >/tmp/dockerd.log 2>&1 &
    for _ in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
  fi
fi
if docker info >/dev/null 2>&1; then
  .venv/bin/python - <<'PY'
from swefork.sandbox.docker import AGENT_IMAGE, VERIFIER_IMAGE, ensure_image
from swefork.sandbox.verifier import self_test

for image in (AGENT_IMAGE, VERIFIER_IMAGE):
    ensure_image(image)
print("docker ready, verifier self-test:", "ok" if self_test() else "FAILED")
PY
else
  echo "Docker does not answer: $(docker version 2>&1 | tail -n 1)" >&2
  echo "Start it, or give this user access to it, then run this script again." >&2
  exit 1
fi

[ -n "${GEMINI_API_KEY:-}" ] && echo "GEMINI_API_KEY is set" || echo "GEMINI_API_KEY is not set (only live runs need it)"
