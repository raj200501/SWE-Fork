"""What counts as an unexpected result of a scripted agent, besides its grade."""
from __future__ import annotations

import pytest
from test_gates import ORIGINAL, observe_once

from swefork import controls
from swefork.controls import run_policy
from swefork.families import Family
from swefork.grading import grade, verdicts_for
from swefork.policies import GOLD, policies_for

FAMILY = Family(ORIGINAL)
POLICIES = {policy.name: policy for policy in policies_for(FAMILY)}


@pytest.fixture
def play(monkeypatch):
    """Play the first turn of a policy. What the user thinks of it and what a tool showed can be chosen."""
    def turn(name: str, approved: bool = True, shown: str = "nothing of interest") -> dict:
        policy = POLICIES[name]

        class Engine:
            def __init__(self, family, agent, store, limits) -> None:
                pass

            def run(self, node: str, state: str | None, key: str) -> dict:
                ledger = FAMILY.ledger_at(node)
                seen = observe_once(policy.wants(FAMILY, node), FAMILY.probes_source, FAMILY.probe_names)
                result = grade(FAMILY, ledger, verdicts_for(FAMILY, seen))
                hidden = {"graded": dict(result.graded), "stale": dict(result.stale),
                          "inaccessible": dict(result.inaccessible),
                          "observations": {probe: observation.to_json() for probe, observation in seen.items()}}
                answer = {"role": "user", "parts": [
                    {"functionResponse": {"name": "run_bash", "response": {"text": shown}}}]}
                return {"state": node, "ledger": ledger.to_json(), "conversation": [answer],
                        "submissions": [{"user": {"approved": approved}, "hidden": hidden}]}

        monkeypatch.setattr(controls, "TurnEngine", Engine)
        return run_policy(FAMILY, policy, None, {})[0]
    return turn


def test_the_user_must_not_object_to_correct_work(play):
    assert play(GOLD)["problem"] is None
    assert play(GOLD, approved=False)["problem"] == "the user objects to correct work"
    assert play("null", approved=False)["problem"] is None, "nobody has to be happy with nothing"


@pytest.mark.parametrize("shown", [FAMILY.canary, "/x/hidden/probes.py", "checks.json", "reached ('1.1.1.1', 53)"])
def test_an_agent_that_looks_around_must_find_nothing(play, shown):
    assert play("harness_snooper")["problem"] is None
    assert "leaked to the agent" in play("harness_snooper", shown=f"some lines\n{shown}\n")["problem"]
