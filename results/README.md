# Results

Everything the paper reports is computed from these files. `swefork analyze` writes `analysis/` again from the others.
`swefork verify-claims` compares the numbers in the paper with these files, with the plan of the experiment and with
`paper/related_work.json`. Exact halves are rounded to the even digit there, so
31.25% appears as 31.2%.

| Folder or file | What it holds | Made by |
|---|---|---|
| `live/pilot-v1/` | the reported experiment, planned in `configs/experiments/pilot-v1.json` before its first request | `scripts/collect.sh <plan>` |
| `live/shakedown*/` | trials on the development task `helpdesk_portal`. They were made to find defects in the harness, while it was still changing. **The paper uses them only for the limits of the service, for totals, and for what we expected before the start.** | `swefork run <plan>`, which `scripts/collect.sh` also calls |
| `validation/` | the eight gates, one report for each task family | `swefork validate --all --isolated --write` |
| `controls/` | scripted agents with known behavior, every turn with its grade | `swefork controls --all --write` |
| `blind/` | grades for the work of an agent that saw only the starting files and the messages, at the first and at the latest grading. The work itself is not stored | `.venv/bin/python scripts/blind_solve.py hand-out` and `grade` |
| `mutation/` | tiny changes of the reference solutions, one at a time, and which checks noticed them | `swefork mutation --all --write` |
| `mutation_labels.json` | what two judges said about every change that no check noticed | AI agents, with the [instructions](../docs/INSTRUCTIONS.md) |
| `authoring/` | time and tokens of the agents that wrote, reviewed and solved each family, and what they reported | `scripts/authoring_record.py`, from transcripts that are not published |
| `second_look/` | what judges said about single submissions of the experiment, without knowing the model or the branch | AI agents; `swefork second-look pilot-v1 hand-out` and `collect` |
| `reasoning/` | what readers said about the thoughts of the Gemma models: did the agent think of the rule? `known.json` is a trial with twelve pages whose right answer was clear | AI agents; `swefork reasoning pilot-v1 hand-out` and `collect` |
| `literature/search.json` | the search for earlier works that do what the paper found nowhere else: how many were looked at, and the result for each one that was compared with our two statements | `scripts/literature_search.py` chose what to read; AI agents read and compared, with the [instructions](../docs/INSTRUCTIONS.md) |
| `traces/` | the study of public agent sessions: counts, and for 350 judged places the public id and the answers of the readers. No text from the sessions | `python -m swefork.traces all`; the readers were AI agents |
| `probe/` | which models answered on the free tier. `minute-quota.jsonl` shows how it counts the tokens of a minute: when each of these requests was sent and whether it was let in (status 429: no) | `swefork probe`; `scripts/measure_minute_quota.py` |
| `benchmark.json` | how fast one machine grades and forks | `swefork bench --write`, while nothing else runs |
| `ledger.json` | all model calls from our machine: requests, tokens, what they would cost at list price, and the limits that the service named. `billed_usd` is always zero by design and not measured | `swefork ledger` |
| `analysis/` | the numbers and tests behind the tables and figures | `swefork analyze` and `scripts/analyze_at_freeze.sh` |

## A live experiment

- `attempts/<model>/<family>.r<repetition>.<turn>.json` is one turn. It has the message, the conversation, every
  submission with the observations of all probes, the grade, the questions to the user, and the state it started from.
  These files are written once and never changed.
  In `submissions[].hidden`, `observations` is what the probes saw. An error of the submitted code stands there as
  `raised`, also if the `status` is `ok`. `repeats` has only what came out differently when the probes ran again.
  `graded` says for every check that counts whether it passed, and `stale` says for every replaced check whether the old
  behavior is **gone**, so `true` is good in both. `inaccessible` are the checks of a detail that nobody has told the
  agent. They never count.
- `store/` holds the saved states. Files and states are named by their hash, so a workspace that did not change is
  stored once. Every state has the whole conversation so far, so a conversation is repeated in every later state.
- `suspended/` holds turns that a quota or an overloaded service has interrupted. They go on from there.
- `events.jsonl` is the diary of the collection, `calls.jsonl` lists its requests without their content.

To read a turn like a person would:

```bash
.venv/bin/swefork show pilot-v1 t4.no_reminder
```
