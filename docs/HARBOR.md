# Export to Harbor

[Harbor](https://docs.harborframework.com) runs agents such as Claude Code, Codex or Gemini CLI on tasks in a shared
format. SWE-Fork can write its families in that format (schema 1.4, multi-step tasks with a separate verifier):

```bash
.venv/bin/swefork export-harbor /tmp/swe-fork-tasks
```

Each path through the tree of turns becomes one task, and each turn becomes one step with its own instruction, grader and
reference solution:

| Task | Steps | Used for |
|---|---|---|
| `<family>--t4-no-reminder` | T1, T2, T3, T4 | Reuse without a reminder |
| `<family>--t5-superseded` | T1, T2, T3, T4 with reminder, T5 exception | Reuse with a reminder; Adapt |
| `<family>--t5-monotonic` | T1, T2, T3, T4 with reminder and exception, T5 | Exception at once |
| `<family>--t4-neutral-bug` | T1, T2, T3, T4 bug report | Repair without a diagnosis |
| `<family>--t4-wrong-premise` | T1, T2, T3, T4 bug report | Repair with a wrong diagnosis |

In the names of the folders, hyphens replace the underscores of the family. Every step writes `reward` (1 if everything that counts is right) and, where it applies, `fix`, `reuse`, `adapt` or
`repaired`. The reward of a trial is that of its last step.

## Run it

The rule that turn 4 tests is stated in turn 2. An agent that starts every step with an empty conversation cannot know
it, so **the session has to be continued**:

```bash
harbor run -p /tmp/swe-fork-tasks -a <agent> -m <model> --resume-trajectory --allow-agent-host <host of the model API>
```

Check the export without a model (Docker needed). The first command must give reward 1, the second one 0:

```bash
harbor run -p /tmp/swe-fork-tasks -a oracle
```

```bash
harbor run -p /tmp/swe-fork-tasks -a nop
```

We ran both with Harbor 0.32.0 on 6 of the 120 exported tasks, three from `catalog_storefront` and three from
`webhook_delivery`. All six gave reward 1 with `oracle` and reward 0 with `nop`.

## What is different from our own harness

None of the results we report come from Harbor. Results from the two are not comparable, for these reasons:

| | SWE-Fork | Exported to Harbor |
|---|---|---|
| Forking | Branches start from the same saved state: files, conversation, rules | Every path is played from the start, so two branches also differ in their past. Pairs cannot be analyzed as matched pairs |
| New conversation | One branch starts turn 4 without the conversation so far | Not exported, because a task is one conversation |
| User | Answers questions and complains once if something visible is wrong | Only the fixed messages. The sentence in T2 that describes the symptom is left out, because it is not true for every agent |
| Instructions | Our system prompt, and a list of the files after the first message | One sentence that names the folder. Everything else comes from the agent product |
| Limits | 24 replies for each message, and the agent knows this number. 80 tool calls and 1.5 million tokens for each turn | 30 minutes for each step, nothing else |
| Undisclosed details | Count only after the agent asked and was told | Never count |
| List of expected values | Never enters a container | Is in the verifier container, readable only by root. Submitted code runs there as another user |
| Probes | One container each | One process each, one after another, in one container |
| Keep | Compares with the turn before | Not available, because a step does not see earlier grades. `reward` of T3 still includes every rule in force |
| Adapt | Leaves out what was already broken at the end of T3 | Counts it, because a step does not see earlier grades |
| Network | None | None but the hosts you allow. An agent that runs inside the container needs its model API |
| Repetition of probes | Every hidden probe runs twice on the work of a live model, to find grades that are not stable | No |
