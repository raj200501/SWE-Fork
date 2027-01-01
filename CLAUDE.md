# Notes for coding agents working on this repository

## Commands

```bash
scripts/bootstrap.sh                                   # environment, git hooks, Docker images
.venv/bin/pytest -n 3 tests/unit                       # seconds, no Docker
.venv/bin/pytest tests/docker                          # minutes, real containers
.venv/bin/ruff check src tests examples scripts recount
scripts/ci.sh push                                     # all that GitHub checks, on a clean copy of HEAD, in minutes
.venv/bin/swefork validate <family>                    # gates E1-E8; --isolated --write for reported runs
.venv/bin/swefork controls <family>                    # scripted agents with known flaws
.venv/bin/swefork mutation <family>                    # how many small changes of the reference the checks notice
.venv/bin/swefork play <name> <file.py>:<function> <family>   # an agent of one's own, see docs/OWN_AGENT.md
.venv/bin/swefork second-look <experiment> hand-out|collect <folder>   # were failed checks fair? judged blind
.venv/bin/swefork reasoning <experiment> hand-out|collect <folder>     # did the agent think of the rule? read blind
.venv/bin/swefork analyze                              # every number in results/analysis
scripts/analyze_at_freeze.sh configs/experiments/pilot-v1.json   # the same with the code of the frozen plan
.venv/bin/swefork paper                                # figures, tables, numbers, report.tex and report.pdf
.venv/bin/swefork verify-claims                        # must print "0 problems"
python3 recount/check.py                               # the same numbers, counted again by programs of others
```

## Rules

- **Nothing may ever cost money.** Live calls go through `FreeTierGuard` and the exact-id allowlist in
  `src/swefork/llm/models.py`. Do not add a model unless Google's price page says "Free of charge" for it. Do not
  loosen the guard, the hard block, or the stop after a quota message without a free-tier label or an answer from a
  model that was not asked for. `examples/` may only talk to this machine.
- **Never write an API key anywhere.** The hooks in `.githooks` scan commits, messages and pushes. Do not skip them.
  They only work after `scripts/bootstrap.sh`.
- **No failed run on GitHub.** Its owner gets a mail for every one. Before a push to `main`, the hook runs the checks of
  GitHub on a clean copy of the commit (`scripts/ci.sh push`) and refuses the push if one fails, or while a service is
  down that a run needs. It takes some minutes. In a fresh clone it only works after `scripts/bootstrap.sh`, too. What
  has passed is remembered, so a second try is quick. Put new checks into `scripts/ci.sh`, not into the workflow file.
  Versions of packages are fixed in `constraints.txt`, those of the build tools in `pyproject.toml`. A test may only
  start the programs that `tests/conftest.py` lists, and it must not fail on a slow machine: wait for an event, never
  for a number of seconds.
- **Results are append-only.** Never edit or delete files in `results/live`. If a grade is wrong, fix the grader and run
  `swefork analyze`; stored observations can be graded again offline.
- **No number in the paper by hand.** `paper/report.md` is the only source. A number is followed by its claim tag,
  `41.7%<!--name-->`, which `paper/claims.spec.json` connects to a result file. Tables between `begin table` and `end`
  are generated, and so are quotes from runs (`begin quote`, described in `paper/quotes.json`). `report.tex`,
  `report.pdf` and `claims.json` come from `swefork paper`.
- **`recount/` shares no code with the analysis.** If a number of the paper gets another meaning, change it there as well,
  from the words of the paper and not by copying.
- **A started experiment is frozen.** Its file, its families and the code must be committed first. Start it with
  `scripts/collect.sh <matrix>`, which works in a checkout of its own under `var/checkouts`.
- **Hidden material stays on the host.** Nothing from `hidden/` may enter an agent's container, and from `reference/`
  only turns that a script has already played for it ("past": "reference"). `checks.json` with the expected
  values may not enter any container, and a probe should report what it saw instead of judging it.
- If you change how a turn is played or what is said, raise `PROTOCOL` in `src/swefork/engine.py`.

## Design in one paragraph

`trajectory.py` defines the tree of turns. `engine.py` plays one turn from a saved state to the next saved state
(`checkpoints.py`); a fork is simply two turns with the same parent. `director.py` is the simulated user. It gets the
messages, its answers and the words that belong to the rule from `family.json`, the checks in `user/` and the sample
data of the repository, but never anything from `hidden/`. `ledger.py` knows which rule holds where and whether it was
disclosed; `grading.py` turns observations of `sandbox/verifier.py` into grades with it. `runner/` turns a frozen JSON
matrix into jobs and survives quota limits, overloads and crashes. `analysis/` grades everything again from raw
observations.

To write a task family, read `docs/AUTHORING.md` and copy the style of `fixtures/families/helpdesk_portal`.
