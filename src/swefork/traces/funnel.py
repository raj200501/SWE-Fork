"""A funnel whose numbers must add up."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any


class DoesNotAddUp(RuntimeError):
    """Units were lost or counted twice. No number of such a funnel can be used."""


@dataclass(frozen=True)
class Gate[Unit]:
    name: str
    question: str
    passes: Callable[[Unit], bool]


def reconcile(total: int, parts: dict[str, int]) -> str:
    """Write the equation "a + b + ... = total", or raise if it is false."""
    if sum(parts.values()) != total:
        raise DoesNotAddUp(f"{parts} do not add up to {total}")
    return " + ".join(f"{count} {name}" for name, count in parts.items()) + f" = {total}"


def passes_all[Unit](gates: Iterable[Gate[Unit]], unit: Unit) -> bool:
    return all(gate.passes(unit) for gate in gates)


def run_funnel[Unit](units: Iterable[Unit], gates: Sequence[Gate[Unit]], total: int) -> dict[str, Any]:
    """Send every unit through the gates in order.

    The first gate that a unit fails is its only rejection bucket. Apart from that, every gate judges every unit, so
    that the table does not hide how many units fail a late gate. ``total`` has to be counted by other means than
    going through ``units``.
    """
    first: Counter[str] = Counter()
    fails: Counter[str] = Counter()
    only: Counter[str] = Counter()
    failed_gates: Counter[int] = Counter()
    for unit in units:
        failed = [gate.name for gate in gates if not gate.passes(unit)]
        failed_gates[len(failed)] += 1
        first[failed[0] if failed else "accepted"] += 1
        fails.update(failed)
        if len(failed) == 1:
            only[failed[0]] += 1
    equation = reconcile(total, {"accepted": first["accepted"], **{gate.name: first[gate.name] for gate in gates}})
    table, remaining = [], total
    for order, gate in enumerate(gates, 1):
        remaining -= first[gate.name]
        table.append({"order": order, "gate": gate.name, "question": gate.question,
                      "rejected": first[gate.name], "rejected_share": ratio(first[gate.name], total),
                      "remaining": remaining, "remaining_share": ratio(remaining, total)})
    flags = [{"gate": gate.name, "fails": fails[gate.name], "fails_share": ratio(fails[gate.name], total),
              "fails_no_other_gate": only[gate.name]} for gate in gates]
    return {"total": total, "accepted": first["accepted"], "accepted_share": ratio(first["accepted"], total),
            "equation": equation, "gates_in_order": table, "multi_flag": flags,
            "units_by_number_of_failed_gates": {str(n): failed_gates[n] for n in range(len(gates) + 1)}}


def ratio(part: float, whole: float) -> float | None:
    return round(part / whole, 6) if whole else None
