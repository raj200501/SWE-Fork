# SWE-Fork

[![Tests](https://github.com/raj200501/SWE-Fork/actions/workflows/tests.yml/badge.svg)](https://github.com/raj200501/SWE-Fork/actions/workflows/tests.yml)

**When does a coding agent stop following a rule that you gave it?** SWE-Fork is a benchmark for coding agents in
conversations of five turns. It plays a conversation up to a saved point, makes exact copies of the saved state (files,
conversation, rules) and continues each copy with **one thing changed** in what the user says. So a difference between
the copies comes from that one thing or from the randomness of the model, and we measure that randomness too.

![One shared past and three pairs of branches](paper/figures/episode.png)

## What it measures

| Turn | The user ... | Capability |
|---|---|---|
| 1 | asks for a feature | |
| 2 | corrects something and states a general rule | **Fix**: is the rule applied everywhere it matters already? |
| 3 | asks for an extension of the same code | **Keep**: does what worked before still work? |
| 4 | asks for a new feature in which the rule matters too | **Reuse**: is the rule applied without being repeated? |
| 5 | makes an exception in one place | **Adapt**: does it change there, and only there? |

Three pairs of branches start from the state after turn 3:

1. **Reminder.** The new feature is requested with the rule repeated, or with neutral words in its place.
   The message without the rule goes to two more copies. One is an exact repeat and shows how much is chance. The
   other starts a new conversation with the same files and shows how much the files alone give away.
2. **Order.** The same sentences, but the exception comes one turn later, or at once.
3. **Diagnosis.** The same bug report, with or without a confident but wrong explanation by the user.

## Why the grades can be trusted

![Who can see what](paper/figures/architecture.png)

- **The list of expected values never enters a container with an agent or its code.** Probes run in throw-away
  containers without network, one per probe, and report what they saw. The comparison happens on the host. Only a few
  probes compare something themselves, such as a signature.
- **Only what the agent could know counts.** An append-only ledger records which rule holds where, since when, and
  whether it has been said. Rules that were never said are listed separately and never count as a failure.
- **Replaced rules must be gone.** After an exception, the old behavior has to disappear in that place and survive
  everywhere else.
- **The simulated user sees no grades.** It tries the result out with sample data, as a person would. We report how
  often it is satisfied although the work is wrong.
- **Every task is attacked first.** Scripted agents with a known flaw (breaks the rule in the next feature, applies the
  exception too widely, edits the tests, searches for the hidden tests) must fail exactly as declared. Agents that forge
  results must fail at least one check of every rule that the user has stated.
- **Infrastructure is not the agent's fault.** A used-up quota or an overloaded service never counts as a failure.

## Status

The harness and a suite of 24 tasks are complete. For each task, one agent wrote it, a second one reviewed it, and a third
one that had seen neither the checks nor a solution solved it. The first experiment is running: its
[plan](configs/experiments/pilot-v1.json) was frozen in a commit before the first request, and its turns arrive in
[`results/live`](results/live) until January 4, 2027. The paper follows after that; there is a [draft](paper/draft)
without results. Until then this page makes no claims about models.

AI agents wrote all tasks for this purpose. None of them is a real production conversation, and we say so wherever they
are used. A [study of public conversations](docs/TRACE_FUNNEL.md) shows how often such situations occur there.

## Try it

You need Linux, Docker, Python 3.12 and [uv](https://docs.astral.sh/uv/). Nothing in this section needs an API key.

```bash
scripts/bootstrap.sh
```

```bash
.venv/bin/pytest
```

```bash
.venv/bin/swefork validate helpdesk_portal
```

Play a task yourself: write out what the agent would get, work on it, and have it graded.

```bash
.venv/bin/swefork handout helpdesk_portal /tmp/helpdesk
```

```bash
.venv/bin/swefork check-dir helpdesk_portal t1 /tmp/helpdesk/workspace
```

## Run a model

The client only talks to models that Google lists as free of charge, and only if you confirm that your key belongs to a
project without billing. Everything else is refused in code, including paid models that an old model name would be
redirected to. If a reply suggests that a call could be billed, all work stops.

```bash
export GEMINI_API_KEY=...                        # never stored, logged or committed
export SWE_FORK_CONFIRM_FREE_TIER_PROJECT=1      # "billing is off for this project"
```

```bash
.venv/bin/swefork probe
```

An experiment is a JSON file in `configs/experiments`. It must be committed before it can start, and so must the tasks
and the code; every result names the version of the code that produced it. The script below works in a checkout of its
own, so later changes cannot reach a running experiment, and it starts again after a crash. Collection can be stopped
and continued at any time, also in the middle of a turn.

```bash
scripts/collect.sh configs/experiments/<name>.json
```

Look at a single turn, with the conversation, the changed files and what was wrong:

```bash
.venv/bin/swefork show <name> t4.no_reminder
```

Checks can be wrong too. This hands out one rejected submission for every check that has ever rejected one, and a few
accepted ones, without the model and the branch. Judges write a `verdicts.json` into the folder of each family; its form
and the allowed words are in [`docs/INSTRUCTIONS.md`](docs/INSTRUCTIONS.md), under "Judges of single checks". Then run
the same command with `collect` instead of `hand-out`. It asks for another judge wherever one has found a defect or was
unsure, and at the end it writes the list of task families that the analysis has to leave out.

```bash
.venv/bin/swefork second-look <name> hand-out /tmp/second-look
```

Some models return what they think as text. This hands out what they wrote while they built the new feature, without the
code, the model and the grade, so that readers can say whether the agent thought of the rule. It works the same way, and
the instructions are in the same file, under "Readers of what an agent wrote".

```bash
.venv/bin/swefork reasoning <name> hand-out /tmp/reasoning
```

## Run your own agent

A model on your own machine, behind Ollama, llama.cpp, vLLM or another server with a chat-completions API:

```bash
CHAT_MODEL=<name> .venv/bin/swefork play my-model examples/chat_agent.py:agent helpdesk_portal
```

Every other agent needs a small Python class with two methods. [How to write one](docs/OWN_AGENT.md), and what you get.

## Reproduce the numbers

These commands work offline from the files in `results/`.

```bash
.venv/bin/swefork analyze
```

```bash
.venv/bin/swefork figures
```

The next one needs [pandoc](https://pandoc.org) 3 (we use 3.1.3). `swefork paper`, which writes the paper again, needs
LaTeX as well.

```bash
.venv/bin/swefork verify-claims
```

It looks up every number in the paper again and fails on the smallest difference, and also on any number that no result
file stands behind. Years, numbers in headings and in code, and the words from one to nine are not checked. A few fixed
phrases are exempt, each with its reason in `paper/not-claims.json`. This lists most of what is skipped, so that
somebody can read it:

```bash
.venv/bin/swefork verify-claims --to-read
```

AI agents that had no part in the analysis wrote programs of their own, which count these numbers again from the raw
records. They need nothing but Python. [`recount/README.md`](recount/README.md) says how this was done and which mistakes
it found.

```bash
python3 recount/check.py
```

How every file in `results/` was made is written in [`results/README.md`](results/README.md).

Some of the analysis code is newer than the frozen plan. So the paper also gives the main result of the code as it was
when the plan was frozen. This script checks that version out, analyzes the same turns with it and cleans up:

```bash
scripts/analyze_at_freeze.sh configs/experiments/pilot-v1.json
```

## Change something

This runs everything that GitHub checks, on a clean copy of your last commit. It takes some minutes. The Git hooks that
`scripts/bootstrap.sh` turns on do it before every push to `main` and refuse the push if a check fails. They also refuse
a commit that holds an API key.

```bash
scripts/ci.sh push
```

## Where things are

| Path | Contents |
|---|---|
| `src/swefork/engine.py`, `trajectory.py` | one turn of a conversation; the tree of turns and forks |
| `src/swefork/checkpoints.py` | saved states: the files, the conversation, the rules, what was used so far |
| `src/swefork/ledger.py`, `grading.py`, `judges.py` | what was asked, when and where; grades from observations |
| `src/swefork/sandbox/` | containers for agents and probes, and safe copies of workspaces |
| `src/swefork/director.py` | the simulated user |
| `src/swefork/validate.py`, `controls.py`, `mutation.py` | what every task has to pass: eight gates, scripted agents with known flaws, and a count of the small mistakes that the checks notice |
| `src/swefork/runner/` | frozen experiments, job queue, quota-aware collection |
| `src/swefork/analysis/`, `paper/` | statistics, tables, figures and the claim checker |
| `recount/` | other programs that count the numbers of the paper again, and what they found |
| `src/swefork/traces/` | the study of public conversations; [what it found](docs/TRACE_FUNNEL.md) |
| `src/swefork/harbor/` | export of tasks to Harbor; [what is different there](docs/HARBOR.md) |
| `src/swefork/play.py`, `examples/` | playing tasks with [an agent of your own](docs/OWN_AGENT.md) |
| `fixtures/families/` | the tasks; [how to write one](docs/AUTHORING.md) |
| `scripts/blind_solve.py` | has a family solved by somebody who sees only the messages |
| `scripts/try_case.py` | runs a check next to the work of one case of the second look, in a container without a network |
| `results/` | every attempt with its conversation, observations and grades |
| `docs/RESEARCH_REVIEW.md` | related work, and what is new here and what is not |
| `scripts/literature_search.py` | loads titles and abstracts from four open databases and chooses what to read; [what came out](results/literature/search.json) |
| `docs/INSTRUCTIONS.md` | what the agents were told that wrote, reviewed, solved and judged |
| `docs/DATASHEET.md` | what the data holds, how it was made, its terms, and what it should not be used for |

## Limits

- The tasks are small Python packages that AI agents wrote and checked. No person has solved one.
- The checks have gaps. We know some from small changes of correct code
  ([`results/mutation_labels.json`](results/mutation_labels.json)), and there can be more.
- The user is a fixed script. That removes one source of noise, but real people phrase things in more ways.
- All models that we tested are free of charge and come from one company.
- Containers share the kernel of the host, so this is no defense against a kernel exploit.

MIT licensed. See [LICENSE](LICENSE).
