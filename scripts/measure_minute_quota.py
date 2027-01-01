"""How does the free tier count the input tokens of a minute? Measures it for one model or several at once.

    .venv/bin/python scripts/measure_minute_quota.py out.jsonl gemma-4-26b-a4b-it gemma-4-31b-it [--minutes 9]

Sends prompts of about the same size to every model, again and again. A refusal says that the minute had no room for it,
every other reply that it had. Each request becomes one line of the file. Nothing else may use these models in the
meantime. The requests go through the guard of the project, so only free models are asked. They count towards the quota.
What came out is described at `TokenMinute` in src/swefork/llm/pacing.py.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

from swefork.llm.costs import CostLedger
from swefork.llm.errors import ServiceUnavailable
from swefork.llm.gemini import AttemptBudget, GeminiClient, http_transport
from swefork.llm.guard import FreeTierGuard
from swefork.llm.pacing import Pacer

VAR = Path(__file__).parents[1] / "var"
AFTER_A_REFUSAL, AFTER_A_REPLY = 4.0, 1.5  # Seconds.


def syllables(tokens: float, rng: random.Random) -> str:
    """New words every time, so that nothing comes from a cache. Each of them is about two tokens."""
    words = ("".join(rng.choice("bdfgklmnprst") + rng.choice("aeiou") for _ in range(2))
             for _ in range(int(tokens / 2)))
    return "Ignore these random syllables and answer only with OK.\n" + " ".join(words)


def measure(model: str, tokens: int, minutes: float, write) -> None:
    last: dict[str, object] = {}

    def transport(url, body, key, patience):
        status, text = http_transport(url, body, key, patience)
        hint = re.search(r'"retryDelay":\s*"([^"]+)"', text)
        last.update(status=status, retry_delay=hint and hint[1])
        return status, text

    client = GeminiClient(FreeTierGuard(VAR / "HALT.json"), CostLedger(VAR / "calls.sqlite3"), transport=transport)
    client._pacers[model] = Pacer(600)  # The limits are what we want to see.
    rng, share, end = random.Random(), 0.6, time.time() + 60 * minutes
    while time.time() < end:
        body = {"contents": [{"role": "user", "parts": [{"text": syllables(tokens * share, rng)}]}],
                "generationConfig": {"maxOutputTokens": 16}}
        sent, size = time.time(), None
        try:
            size = client.generate(model, body, purpose="probe", budget=AttemptBudget(1, 10**9),
                                   max_transient_retries=0).usage["prompt"]
            share *= tokens / size  # The first answers tell how many tokens these words really are.
        except ServiceUnavailable:
            pass
        row = {"model": model, "sent": datetime.fromtimestamp(sent, UTC).isoformat(timespec="milliseconds")[:-6] + "Z",
               "seconds": round(time.time() - sent, 2), "status": last["status"], "about_tokens": size or tokens,
               "prompt_tokens": size, "retry_delay": last["retry_delay"]}
        write({name: value for name, value in row.items() if value is not None})
        time.sleep(AFTER_A_REFUSAL if last["status"] == 429 else AFTER_A_REPLY)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    parser.add_argument("models", nargs="+")
    parser.add_argument("--minutes", type=float, default=9)
    parser.add_argument("--tokens", type=int, default=10_000, help="the size of a prompt")
    args = parser.parse_args()
    lock = threading.Lock()

    def write(row: dict[str, object]) -> None:
        with lock, args.out.open("a") as file:
            file.write(json.dumps(row, separators=(",", ":")) + "\n")

    threads = [threading.Thread(target=measure, args=(model, args.tokens, args.minutes, write))
               for model in args.models]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


if __name__ == "__main__":
    main()
