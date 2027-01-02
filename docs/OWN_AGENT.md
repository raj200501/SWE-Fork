# Run your own agent

There are three ways, from little to no code:

1. **A model on your own machine**, behind a server with a chat-completions API (Ollama, llama.cpp, vLLM and others):
   use the example in this repository.
2. **Any other model or agent loop:** write a small Python class.
3. **Finished products** such as Claude Code, Codex or Gemini CLI: export the tasks to [Harbor](HARBOR.md). They then run
   with their own tools, but the branches of a fork no longer start from one saved state.

This page is about the first two. Both run in our harness: the same tools, containers, simulated user, saved states and
checks as in the paper. Only the model is yours.

## A local model

```bash
export CHAT_URL=http://localhost:11434/v1 CHAT_MODEL=<name of the model on your server>
```

```bash
.venv/bin/swefork play my-model examples/chat_agent.py:agent helpdesk_portal
```

This plays all twelve turns of the development task, one after another. Without the name of a task it plays the whole
suite. `--turns t1 t2` plays only some turns, `--reps 3` plays every task three times. Finished turns are stored in
`var/play/my-model`. If you stop and start the same command again, it goes on with the turns that are missing.

The example refuses to talk to any other machine, because nothing in this repository may ever cause a bill. The server
has to support tool calls for the model that you choose, and it needs room for a long conversation. We suggest 64,000
tokens. Many servers give a model much less unless you ask for more, and then it may not see what the user said at the
beginning. Ollama, for example, takes about 4,000 tokens on most machines. This starts it with more:

```bash
OLLAMA_CONTEXT_LENGTH=64000 ollama serve
```

One reply may have up to 16,384 tokens, as in our experiments. We tried the example with the server of llama.cpp and two
small Qwen3 models (0.6B and 4B) on a machine without a graphics card. Both could use the tools, and a turn took several
minutes. This server also keeps old prompts in memory, by default up to 8 GB. If that is too much, start it with
`--cache-ram 0`.

## An agent of your own

`swefork play <name> <file.py>:<function>` calls the function with the number of replies that the agent has for each
message of the user. The function returns an object with two methods:

```python
from swefork.agents import Step
from swefork.llm.gemini import AttemptBudget, Reply


class MyAgent:
    def describe(self) -> dict:
        """Everything that could change results: kind, model, prompt, settings. It is stored with every turn.
        "kind" is any word but "scripted", which is reserved for scripts whose turns are never counted."""

    def reply(self, contents: list[dict], step: Step, budget: AttemptBudget, run_key: str) -> Reply:
        """The next message of the model for this conversation."""
        answer = ...  # Ask your model here.
        return Reply({"role": "model", "parts": [{"text": answer}]}, "stop", "my-model-1",
                     {"prompt": 900, "output": 40}, latency_ms=1200)
```

`contents` is the conversation so far, a list of `{"role": "user" or "model", "parts": [...]}`. A part is one of these:

| Part | Meaning |
|---|---|
| `{"text": "..."}` | What the user or the model says |
| `{"functionCall": {"name": "...", "args": {...}}}` | The model uses a tool |
| `{"functionResponse": {"name": "...", "response": {...}}}` | What the tool returned. Results come in the order of the calls |

`reply` returns a `Reply` with the new item, the reason why the model stopped, the version of the model, the tokens that
it read and wrote (both are needed; say 0 if you do not know them) and the time in milliseconds. The harness runs the
tools that it names, and asks for the next reply until the agent calls `submit_stage`. The tools are described in
`swefork.tools.DECLARATIONS`, and our prompt is `swefork.agents.SYSTEM_PROMPT`.
[`examples/chat_agent.py`](../examples/chat_agent.py) is a complete agent.

- You may leave things out of the conversation before you send it, as we do for the Gemma models. Say so in `describe`.
- A reply without text and without a tool call counts as unusable, and the same conversation is sent again.
- If your code raises an error, the turn is not stored, and the same command plays it again from its start.
- `step` tells the turn and the number of the reply. `budget` and `run_key` are for clients that send a request more than
  once; a simple agent ignores them.

## What you get

At the end, the command counts how often the agent showed each capability, and compares the branches of every fork. It
looks like this (these numbers are made up):

```text
fix         1 of 1
keep        1 of 1
reuse       0 of 1
adapt       1 of 1
reminder    1 pairs: t4.no_reminder 0, t4.explicit_reminder 1, different in 1
...
```

`summary.json` in the same folder has the intervals and the exact tests of the paper for these numbers. A few runs say
little: even the same message can lead to another end, and the fork `placebo` (the *repeat* of the paper) shows how
often.

Look at one turn, with the conversation, the changed files and the failed checks:

```bash
.venv/bin/swefork show my-model t4.no_reminder
```

Two things to know before you compare with the paper. The results there come from a plan that was frozen before its first
request, and this command has none. And the tasks are public, so a newer model may have seen them.
