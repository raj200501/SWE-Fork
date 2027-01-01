"""Draw the sample that other readers judge without knowing what the detectors said.

Marked and unmarked messages are drawn separately, because most labels are rare. The weight of an item is the number
of messages it stands for, so that precision, misses and corrected shares can be estimated from the judgements.
"""
from __future__ import annotations

import random
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from swefork.traces.audit import REUSE
from swefork.traces.clean import mask
from swefork.traces.detect import LABELS
from swefork.traces.results import Conversation
from swefork.traces.talk import Talk, Turn
from swefork.util.jsonio import canonical, write_atomic, write_json

SEED = 20270103
MESSAGES_PER_CELL = 20  # Per corpus, label and decision: 40 marked and 40 unmarked messages for every label.
CONVERSATIONS_PER_CORPUS = 15
REUSE_QUESTION = ("After stating a standing rule, does the person later ask for different work to which the rule would "
                  "apply?")
CONTEXT, SHOWN_EARLIER, SHOWN_LATER = 3, 5, 25


def _clip(text: str, head: int, tail: int) -> str:
    """Masked text without its middle, if it is long."""
    text = mask(text).strip()
    cut = len(text) - head - tail
    return text if cut <= 0 else f"{text[:head]}\n[... {cut} characters left out ...]\n{text[-tail:]}"


def _show(number: int, turn: Turn, head: int, tail: int) -> str:
    return f"[{number}] {_clip(turn.raw, head, tail) or '(no text: a button or a stored command)'}"


def message_text(talk: Talk, place: int) -> str:
    """The message to judge, after the person's first message and the last few before it."""
    earlier = sorted({0, *range(max(0, place - CONTEXT), place)})
    shown = "\n\n".join(_show(i + 1, talk.turns[i], 500, 200) for i in earlier)
    return (f"EARLIER MESSAGES OF THE SAME PERSON (first one and up to {CONTEXT} before the message):\n\n{shown}\n\n"
            f"MESSAGE TO JUDGE:\n\n{_show(place + 1, talk.turns[place], 3000, 1000)}")


def conversation_text(talk: Talk) -> str:
    """The person's messages in order. Of a long conversation, those around and after the first detected rule."""
    rule = next(i for i, turn in enumerate(talk.turns) if i and "standing_rule" in turn.labels)
    shown = range(max(0, rule - SHOWN_EARLIER), min(len(talk.turns), rule + SHOWN_LATER))
    return (f"MESSAGES {shown.start + 1} TO {shown.stop} OF {len(talk.turns)} OF ONE PERSON TO THE AGENT:\n\n"
            + "\n\n".join(_show(i + 1, talk.turns[i], 700, 300) for i in shown))


def _messages(conversations: Sequence[Conversation], label: str, marked: bool) -> list[tuple[Conversation, int]]:
    return [(c, place) for c in conversations for place, turn in enumerate(c.talk.turns)
            if place and turn.words and (label in turn.labels) == marked]


def _cells(corpora: Mapping[str, Sequence[Conversation]]) -> Iterator[tuple[dict[str, Any], str, int, list[Any]]]:
    """Description, kind, sample size and members of every group that is sampled on its own."""
    for corpus, conversations in sorted(corpora.items()):
        ordered = sorted(conversations, key=lambda c: c.id)
        for label in LABELS:
            for marked in (True, False):
                yield ({"corpus": corpus, "label": label, "detector": marked}, "turn", MESSAGES_PER_CELL,
                       _messages(ordered, label, marked))
        yield ({"corpus": corpus, "label": REUSE}, "conversation", CONVERSATIONS_PER_CORPUS,
               [(c, None) for c in ordered if c.talk.has("standing_rule")])


def draw(corpora: Mapping[str, Sequence[Conversation]]) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Items without any trace of the detector's decision, and the key that holds it."""
    drawn = []
    for cell, kind, size, members in _cells(corpora):
        rng = random.Random(f"{SEED} {sorted(cell.items())}")
        chosen = rng.sample(members, min(size, len(members)))
        for conversation, place in chosen:
            talk = conversation.talk
            text = conversation_text(talk) if place is None else message_text(talk, place)
            where = {"conversation": conversation.id, "cluster": conversation.cluster}
            if place is None:
                cell = cell | {"detector": talk.after_rule("new_work")}
            else:
                where |= {"session": talk.turns[place].session, "message": place + 1}
            drawn.append(({"kind": kind, "label_to_judge": cell["label"], "text": text},
                          cell | where | {"kind": kind, "cell_members": len(members), "cell_drawn": len(chosen),
                                          "weight": round(len(members) / len(chosen), 6)}))
    random.Random(SEED).shuffle(drawn)
    names = [f"item-{number:03d}" for number in range(1, len(drawn) + 1)]
    return ([{"item": name, **item} for name, (item, _) in zip(names, drawn, strict=True)],
            {"schema_version": 1, "seed": SEED, "definitions": {**LABELS, REUSE: REUSE_QUESTION},
             "items": {name: secret for name, (_, secret) in zip(names, drawn, strict=True)}})


def write(corpora: Mapping[str, Sequence[Conversation]], folder: Path) -> dict[str, Any]:
    """Store both files outside the repository, because the items hold words of people. Gives back the key."""
    items, key = draw(corpora)
    write_atomic(folder / "items.jsonl", b"".join(canonical(item) + b"\n" for item in items))
    write_json(folder / "key.json", key)
    return key
