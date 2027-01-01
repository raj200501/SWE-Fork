# Results

Everything the paper reports is computed from these files. `swefork analyze` writes `analysis/` again from the others, and
`swefork verify-claims` compares every number in the paper with it. Exact halves are rounded to the even digit there, so
31.25% appears as 31.2%.

| Folder or file | What it holds |
|---|---|
| `live/pilot-v1/` | the reported experiment, planned in `configs/experiments/pilot-v1.json` before its first request |
| `live/shakedown*/` | trials on the development task `helpdesk_portal`. They were made to find defects in the harness, while it was still changing. **No result in the paper comes from them.** |
| `validation/` | the eight gates, one report for each task family |
| `controls/` | scripted agents with known behavior, every turn with its grade |
| `blind/` | solutions by an agent that knew only the messages: the first grade, and the grade after repairs |
| `mutation/` | tiny changes of the reference solutions, one at a time, and which checks noticed them |
| `mutation_labels.json` | what two judges said about every change that no check noticed |
| `authoring/` | time and tokens of the agents that wrote, reviewed and solved each family, and what they reported |
| `second_look/` | what judges said about single submissions of the experiment, without knowing the model or the branch |
| `traces/` | the study of public agent sessions: counts only, no text from the sessions |
| `probe/` | which models answered on the free tier |
| `ledger.json` | all model calls of the project: list price, what was billed, and the limits that the service named |
| `analysis/` | the numbers and tests behind the tables and figures |

## A live experiment

- `attempts/<model>/<family>.r<repetition>.<turn>.json` is one turn. It has the message, the conversation, every
  submission with the observations of all probes, the grade, the questions to the user, and the state it started from.
  These files are written once and never changed.
- `store/` holds the saved states. Workspaces and conversations are named by their hash, so equal content exists once.
- `suspended/` holds turns that a quota or an overloaded service has interrupted. They go on from there.
- `events.jsonl` is the diary of the collection, `calls.jsonl` lists its requests without their content.

To read a turn like a person would:

```bash
.venv/bin/swefork show pilot-v1 t4.no_reminder
```
