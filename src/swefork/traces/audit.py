"""How often the detectors are wrong, worked out from the answers of the audit.

Two readers judged every item of ``sample.py`` without knowing what the detectors said, and a third one settled what
the two disagreed on or could not tell. All three are AI agents, not people. ``collect`` joins their answers
with the key of the sample and leaves every word behind. ``analyse`` needs nothing but the file that this makes.
"""
from __future__ import annotations

import json
import math
import random
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path
from statistics import fmean
from typing import Any

from swefork.analysis.stats import Interval, cohen_kappa, wilson
from swefork.traces.funnel import ratio
from swefork.traces.shares import exact
from swefork.util.jsonio import read_json

Row = Mapping[str, Any]
REUSE = "reuse_opportunity"
READERS = ("Three AI agents of the same kind. No person judged these items. The first two worked independently and "
           "without the decisions of the detectors. The third settled what they left open, before it looked at the "
           "decisions. Later a correction of the code changed the sample. Answers for items that stayed the same were "
           "kept. Three new agents judged the others (round 2) in the same way. They also got some of the earlier "
           "items, without being told which.")
INSTRUCTION = ("Apply the definitions literally. The text may be in any language. Judge only what the human wrote, not "
               "quoted or pasted material.")
DEFINITIONS = {  # All three readers were given these.
    "correction": "The human says that something the agent already did is wrong, missing or not as wanted. Asking for "
                  "additional new work is not a correction.",
    "standing_rule": "The human states how things are to be done beyond the edit at hand, so that it holds for several "
                     "places or for later work ('never ...', 'all endpoints must ...', 'in this project we ...'). A "
                     "one-off instruction is not a standing rule.",
    "scoped_exception": "The human limits a rule or a behaviour to certain places, or carves out a place where it does "
                        "not hold ('except in tests', 'only for admins', 'keep the old behaviour for v1').",
    "revision": "The human changes or withdraws something that they themselves asked for earlier in the same "
                "conversation.",
    REUSE: "Only for conversations with a standing rule: a later human turn asks for different work to which the "
           "earlier rule also applies."}
COLUMNS = {
    "item": "number of the item in the shuffled sample",
    "label": "what had to be judged",
    "conversation": "id of the task in AgentLogs, or of the session in DataClaw",
    "session": "id of the session that holds the message",
    "message": "which message of the person it is, counted from 1 within the conversation",
    "detector": "what the code said. For reuse_opportunity: whether it saw any new work after the rule",
    "weight": "how many messages or conversations the item stands for",
    "reader_one": "answer of the first reader: yes, no or unclear",
    "reader_two": "answer of the second reader: yes, no or unclear",
    "settled": "their answer if it was the same yes or no, otherwise the answer of the third reader",
    "rule_confirmed": "whether the third reader, alone, sees a standing rule in the person's own later messages",
    "round": "2 if the item was judged in the second round",
    "read_again": "what the second round said about an item that the first one had judged. It counts nowhere else"}
FROM_THIRD = {"rule": "rule_confirmed", "round": "round", "again": "read_again"}
FROM_KEY = ("corpus", "label", "conversation", "session", "message", "detector", "weight")
METHOD = ("Each judged message counts for as many messages as it stands for, and the distances to the exact binomial "
          "limits for marked and for unmarked messages are combined as the root of the sum of their squares (MOVER: "
          "Zou, Huang and Zhang, Computational Statistics and Data Analysis 53, 2009).")
CAVEATS = (
    "All three readers are AI agents of the same kind. That two of them agree is weaker evidence than that "
    "two people agree.",
    "The intervals are about the follow-up messages that were read in each collection. How these were chosen adds "
    "uncertainty that is not in them.",
    "Half of the judged messages are marked ones, so kappa describes this sample and not a random one.",
    "The conversations for reuse_opportunity were drawn among those with a marked rule. Where the mark is wrong the "
    "answer is no, so the share among conversations with a real rule is higher.")
CHECK_SEED, AUDITS, MISS_RATES = 20270104, 1000, (0, 0.005, 0.0075, 0.01, 0.02, 0.05, 0.2)


# The label file ----------------------------------------------------------------------------------

def _answers(path: Path) -> dict[str, dict[str, Any]]:
    return {row["item"]: row for row in map(json.loads, path.read_bytes().splitlines())}


def _open(one: str, two: str) -> bool:
    """Whether the first two answers leave the question open."""
    return one != two or one == "unclear"


def _places(key: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Where each item is in the public data, and what the detector said about it."""
    return [{"item": int(name.removeprefix("item-")), **{field: secret[field] for field in FROM_KEY if field in secret}}
            for name, secret in sorted(key["items"].items())]


def collect(folder: Path) -> dict[str, Any]:
    """Join the key of the sample with the answers of the three readers, without the reasons they gave.

    Every line of ``labels_one.jsonl``, ``labels_two.jsonl`` and ``labels_settled.jsonl`` has an ``item`` and an
    ``answer``. In the last file, conversations also have a ``rule``: true if they contain a real standing rule. It can
    also say that an item was judged in a second ``round``, or what that round said about an item of the first one
    (``again``).
    """
    key = read_json(folder / "key.json")
    one, two, third = (_answers(folder / f"labels_{reader}.jsonl") for reader in ("one", "two", "settled"))
    rows = []
    for name, place in zip(sorted(key["items"]), _places(key), strict=True):
        first, second, last = one[name]["answer"], two[name]["answer"], third.get(name, {})
        settled = last.get("answer", first)
        if _open(first, second) != ("answer" in last) or settled not in ("yes", "no"):
            raise ValueError(f"{name}: the third reader has to answer what the others left open, and nothing else")
        rows.append(place | {"reader_one": first, "reader_two": second, "settled": settled}
                    | {column: last[name] for name, column in FROM_THIRD.items() if name in last})
    return {"schema_version": 1, "readers": READERS, "instruction": INSTRUCTION, "definitions": DEFINITIONS,
            "columns": COLUMNS, "items": rows}


def fits(labels: Mapping[str, Any], key: Mapping[str, Any]) -> bool:
    """Whether the stored answers belong to the sample with this key."""
    stored = [{field: row[field] for field in ("item", *FROM_KEY) if field in row} for row in labels["items"]]
    return stored == _places(key)


# Estimates ---------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Stratum:
    """The messages that a detector marked, or those that it did not: all, those judged, and how many have the label."""
    members: int
    judged: int
    hits: int


def corrected(strata: Sequence[Stratum], limits: Callable[[int, int], Interval] = exact) -> dict[str, float]:
    """The share of the label among all messages. ``METHOD`` says how."""
    total = sum(stratum.members for stratum in strata)
    share = below = above = 0.0
    for stratum in strata:
        part, found = stratum.members / total, stratum.hits / stratum.judged
        interval = limits(stratum.hits, stratum.judged)
        share += part * found
        below += (part * (found - interval.low)) ** 2
        above += (part * (interval.high - found)) ** 2
    return {"share": round(share, 6), "low": round(max(0.0, share - math.sqrt(below)), 6),
            "high": round(min(1.0, share + math.sqrt(above)), 6)}


def caught(marked: Stratum, unmarked: Stratum) -> float | None:
    """Which part of the messages with the label is marked, if the few judged ones are taken at face value."""
    right, missed = (stratum.members * stratum.hits / stratum.judged for stratum in (marked, unmarked))
    return ratio(right, right + missed)


def _judge_again(stratum: Stratum, true: int, rng: random.Random) -> Stratum:
    """Draw as many messages as were judged from a stratum in which ``true`` of them have the label."""
    return replace(stratum, hits=sum(rng.sample((1, 0), stratum.judged, counts=(true, stratum.members - true))))


def check_intervals(detectors: Sequence[tuple[Stratum, Stratum]]) -> dict[str, Any]:
    """Repeat the audit on invented truths, and count how often the interval holds the true share.

    Every case has the real numbers of messages and the observed precision of one detector. Only the share of misses
    is varied, because the audit knows least about it. Wilson limits are tried too, to see whether they would do.
    """
    rng, limits = random.Random(CHECK_SEED), {"exact": exact, "wilson": wilson}
    held: dict[str, list[float]] = {name: [] for name in limits}
    for (marked, unmarked), miss_rate in product(detectors, MISS_RATES):
        right, missed = round(marked.members * marked.hits / marked.judged), round(unmarked.members * miss_rate)
        share = (right + missed) / (marked.members + unmarked.members)
        audits = Counter((_judge_again(marked, right, rng), _judge_again(unmarked, missed, rng)) for _ in range(AUDITS))
        for name, shares in held.items():
            found = {audit: corrected(audit, limits[name]) for audit in audits}
            shares.append(sum(times for audit, times in audits.items()
                              if found[audit]["low"] <= share <= found[audit]["high"]) / AUDITS)
    return {"seed": CHECK_SEED, "cases": len(held["exact"]), "audits_per_case": AUDITS, "miss_rates": MISS_RATES,
            "coverage": {name: {"lowest": min(shares), "mean": round(fmean(shares), 6)}
                         for name, shares in held.items()}}


# Results -----------------------------------------------------------------------------------------

def _hits(rows: Sequence[Row], reader: str = "settled") -> int:
    """How often a reader said yes. One who could not tell counts as no."""
    return sum(row[reader] == "yes" for row in rows)


def _share(rows: Sequence[Row]) -> dict[str, Any]:
    interval = wilson(_hits(rows), len(rows))
    return {"count": _hits(rows), "of": len(rows), "share": ratio(_hits(rows), len(rows)),
            "low": round(interval.low, 6), "high": round(interval.high, 6)}


def _stands_for(rows: Sequence[Row]) -> int:
    """The weights of a group that was sampled on its own add up to the size of the group."""
    return round(sum(row["weight"] for row in rows))


def _split(rows: Sequence[Row]) -> tuple[list[Row], list[Row]]:
    """What the detector marked, and the rest."""
    return [row for row in rows if row["detector"]], [row for row in rows if not row["detector"]]


def _strata(rows: Sequence[Row], reader: str = "settled") -> tuple[Stratum, Stratum]:
    marked, unmarked = (Stratum(_stands_for(group), len(group), _hits(group, reader)) for group in _split(rows))
    return marked, unmarked


def agreement(rows: Sequence[Row]) -> dict[str, Any]:
    one, two = ([row[reader] for row in rows] for reader in ("reader_one", "reader_two"))
    pairs = list(zip(one, two, strict=True))
    same = sum(first == second for first, second in pairs)
    return {"items": len(rows), "same_answer": {"count": same, "of": len(rows), "share": ratio(same, len(rows))},
            "kappa": round(cohen_kappa(one, two), 6), "settled_by_third_reader": sum(_open(*pair) for pair in pairs),
            "one_yes_and_one_no": sum(set(pair) == {"yes", "no"} for pair in pairs)}


def detector(rows: Sequence[Row]) -> dict[str, Any]:
    """How good the marks of one detector in one collection are, and the share of messages that follows from that."""
    marked, unmarked = _split(rows)
    return {"marked_share": {"count": _stands_for(marked), "of": _stands_for(rows),
                             "share": ratio(_stands_for(marked), _stands_for(rows))},
            "precision": _share(marked), "miss_rate": _share(unmarked), "corrected_share": corrected(_strata(rows)),
            "caught_at_face_value": caught(*_strata(rows)),
            "corrected_share_by_one_reader": {
                reader: corrected(_strata(rows, reader)) for reader in ("reader_one", "reader_two")}}


def reuse(rows: Sequence[Row]) -> dict[str, Any]:
    """How many conversations with a rule have a later request that gives reason to apply it again."""
    later_work, none = _split(rows)
    return {"conversations_with_marked_rule": _stands_for(rows), "share_if_rule_marked": _share(rows),
            "share_if_rule_confirmed": _share([row for row in rows if row["rule_confirmed"]]),
            "share_if_later_work_marked": _share(later_work), "share_if_no_later_work_marked": _share(none)}


def second_round(rows: Sequence[Row]) -> dict[str, Any]:
    """How many items were judged later, and whether the later readers agree with the earlier ones."""
    again = [row["read_again"] == row["settled"] for row in rows if "read_again" in row]
    return {"items": sum(row.get("round") == 2 for row in rows),
            "same_answer_as_the_first": {"count": sum(again), "of": len(again)}}


def analyse(labels: Mapping[str, Any]) -> dict[str, Any]:
    """Everything that is reported about the audit, from the label file alone."""
    rows = labels["items"]
    corpora, names = sorted({row["corpus"] for row in rows}), sorted(labels["definitions"])
    audited = [name for name in names if name != REUSE]

    def cell(corpus: str, name: str) -> list[Row]:
        return [row for row in rows if (row["corpus"], row["label"]) == (corpus, name)]

    return {"schema_version": 1, "readers": labels["readers"], "method": METHOD, "caveats": CAVEATS,
            "items": len(rows), "settled_by_third_reader": agreement(rows)["settled_by_third_reader"],
            "second_round": second_round(rows),
            "agreement": {name: agreement([row for row in rows if row["label"] == name]) for name in names},
            "detectors": {corpus: {name: detector(cell(corpus, name)) for name in audited} for corpus in corpora},
            REUSE: {corpus: reuse(cell(corpus, REUSE)) for corpus in corpora},
            "check_of_intervals": check_intervals([_strata(cell(corpus, name)) for corpus in corpora
                                                   for name in audited])}
