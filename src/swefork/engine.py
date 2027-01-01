"""Run one turn of an episode: message, agent loop, submission, user reaction, grading.

A turn starts from a stored state and ends in a new one, so any number of branches can
start from the same parent. If a daily quota ends in the middle of a turn, the turn is
suspended with everything it has done and continues later without repeating a request.
"""
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass
from typing import Any

from swefork.agents import Agent, Step
from swefork.checkpoints import State, Store
from swefork.director import Director, Phrasing, as_authored, user_view
from swefork.families import Family
from swefork.grading import grade, observe_hidden, verdicts_for
from swefork.ledger import Ledger
from swefork.llm.errors import (
    AttemptCapReached,
    DailyQuotaExhausted,
    Interrupted,
    PromptTooLarge,
    ServiceUnavailable,
)
from swefork.llm.gemini import AttemptBudget, Reply
from swefork.sandbox.agent_box import AgentBox
from swefork.sandbox.tree import Tree, WorkspaceRejected
from swefork.tools import ASK, SUBMIT, call_tool
from swefork.trajectory import NODES, Node
from swefork.util.clock import iso, utc_now
from swefork.util.redact import redact

PROTOCOL = 5  # Raise this when a change here could alter results. It is part of every run key.
NUDGE = "If you have finished, please call submit_stage. Otherwise go on."
SPENT = ("requests", "tokens", "tool_calls")
_STOP_REASONS = {DailyQuotaExhausted: "quota", ServiceUnavailable: "unavailable", Interrupted: "stopped"}


@dataclass(frozen=True)
class TurnLimits:
    requests: int = 20              # Model replies per user message. The agent is told this number.
    tokens: int = 1_500_000         # Input and output together, per turn.
    tool_calls: int = 80
    corrections: int = 1            # Complaints per turn, only before the checkpoint.
    malformed_replies: int = 2
    grade_repeats: int = 2          # Hidden probes run this often, to measure their stability.


class Suspended(Exception):
    """The turn stopped for a reason that is not the agent's. ``state`` can be resumed.

    ``progress`` tells how many replies arrived since the turn was started or resumed.
    """

    def __init__(self, state: str, reason: str, cause: Exception, progress: int = 0) -> None:
        super().__init__(f"suspended ({reason}): {cause}")
        self.state, self.reason, self.cause, self.progress = state, reason, cause, progress


def _say(contents: list[dict[str, Any]], text: str) -> None:
    """Add a user message. It joins the tool results if those are still unanswered."""
    if contents and contents[-1]["role"] == "user":
        contents[-1]["parts"].append({"text": text})
    else:
        contents.append({"role": "user", "parts": [{"text": text}]})


def _without_signatures(contents: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The conversation for reading. Opaque signatures stay only in the stored state."""
    return [{"role": item["role"], "parts": [{k: v for k, v in part.items() if k != "thoughtSignature"}
                                             for part in item.get("parts", [])]} for item in contents]


def overview(tree: Tree) -> str:
    files = [path for path in tree.files() if not path.startswith(".git/")]
    return "Files in /workspace:\n" + "\n".join(files)


class TurnEngine:
    def __init__(self, family: Family, agent: Agent, store: Store, limits: TurnLimits | None = None,
                 phrasing: Phrasing = as_authored) -> None:
        self.family, self.agent, self.store = family, agent, store
        self.limits = limits or TurnLimits()
        self.director, self.phrasing = Director(user_view(family, phrasing)), phrasing.__name__

    def initial_state(self) -> State:
        tree = self.family.start_with_git.nested("workspace")
        return State(self.family.slug, self.family.digest, self.store.put_tree(tree),
                     ledger=self.family.new_ledger().to_json(), user={"questions": [], "sees_problem": False},
                     spent=dict.fromkeys(SPENT, 0))

    def run(self, node_id: str, parent: str | None, run_key: str) -> dict[str, Any]:
        """Run or resume a turn. ``parent`` names a stored state; None starts an episode."""
        node = NODES[node_id]
        state = self.store.get_state(parent) if parent else self.initial_state()
        if state.family_digest != self.family.digest:
            raise ValueError(f"state belongs to another version of {self.family.slug}")
        if state.turn is None:
            last = state.path[-1] if state.path else None
            if last != node.parent:
                raise ValueError(f"{node_id} must follow {node.parent}, not {last}")
            state = self._open_turn(node, state, parent)
        elif state.turn["node"] != node_id:
            raise ValueError(f"suspended turn is {state.turn['node']}, not {node_id}")
        ledger = self.family.load_ledger(state.ledger)
        with AgentBox(self.store.get_tree(state.tree)) as box:
            return self._play(node, state, ledger, box, run_key)

    def _open_turn(self, node: Node, before: State, parent: str | None) -> State:
        state = copy.deepcopy(before)
        ledger = self.family.load_ledger(state.ledger)
        visible = bool(state.user["sees_problem"])
        message = self.director.message(node.id, visible)
        self.family.disclose(ledger, node)
        state.ledger = ledger.to_json()
        if node.new_chat:
            state.contents = []
        first = not state.contents
        state.turn = {"node": node.id, "parent": parent, "message": message, "problem_was_visible": visible,
                      "contents_before": len(state.contents), "started_at": iso(utc_now()), "correction": 0,
                      "phase_requests": 0, "nudged": False, "malformed": 0, "steps": [], "submissions": [],
                      "suspensions": [], "spent": dict.fromkeys(SPENT, 0)}
        if state.contents and state.contents[-1]["role"] == "user":
            # The unanswered tool results of the last turn and the new message form one item.
            state.turn["contents_before"] -= 1
        _say(state.contents, message)
        if first:
            _say(state.contents, overview(self.store.get_tree(state.tree).under("workspace")))
        return state

    def _play(self, node: Node, state: State, ledger: Ledger, box: AgentBox, run_key: str) -> dict[str, Any]:
        turn = state.turn
        assert turn is not None
        earlier = turn["spent"]["requests"]
        while True:
            try:
                how, summary = self._converse(node, state, ledger, box, run_key)
            except (DailyQuotaExhausted, ServiceUnavailable, Interrupted) as stop:
                reason = _STOP_REASONS[type(stop)]
                turn["suspensions"].append({"at": iso(utc_now()), "reason": reason})
                state.ledger = ledger.to_json()
                state.tree = self.store.put_tree(box.snapshot())
                raise Suspended(self.store.put_state(state), reason, stop,
                                turn["spent"]["requests"] - earlier) from stop
            complaint = self._submit(node, state, ledger, box, how, summary)
            may_complain = node.parent is None or node.id in ("t2", "t3")
            if complaint is None or not may_complain or turn["correction"] >= self.limits.corrections:
                return self._close_turn(node, state, ledger, run_key)
            turn["correction"] += 1
            turn.update(phase_requests=0, nudged=False, malformed=0)
            _say(state.contents, complaint)

    def _converse(self, node: Node, state: State, ledger: Ledger, box: AgentBox,
                  run_key: str) -> tuple[str, str | None]:
        """Let the agent work until it hands over. Returns how the turn ended, and its summary."""
        turn, limits = state.turn, self.limits
        assert turn is not None
        while True:
            if turn["phase_requests"] >= limits.requests:
                return "request_cap", None
            if turn["spent"]["tokens"] >= limits.tokens or turn["spent"]["tool_calls"] >= limits.tool_calls:
                return "budget_cap", None
            budget = AttemptBudget(limits.requests - turn["phase_requests"], limits.tokens - turn["spent"]["tokens"])
            step = Step(node.id, turn["correction"], turn["phase_requests"])
            try:
                reply = self.agent.reply(state.contents, step, budget, run_key)
            except AttemptCapReached:
                return "budget_cap", None
            except PromptTooLarge:
                return "context_cap", None
            self._account(turn, reply)
            calls = reply.function_calls
            if calls:
                state.contents.append(reply.content)
                summary = self._run_calls(node, state, ledger, box, calls)
                if summary is not None:
                    return "submitted", summary
                continue
            if not reply.text.strip():
                turn["malformed"] += 1
                if turn["malformed"] > limits.malformed_replies:
                    return f"no_usable_reply:{reply.finish_reason}", None
                continue  # The same conversation is sent again.
            state.contents.append(reply.content)
            if turn["nudged"]:
                return "text_only", reply.text[:2000]
            turn["nudged"] = True
            _say(state.contents, NUDGE)

    def _account(self, turn: dict[str, Any], reply: Reply) -> None:
        turn["phase_requests"] += 1
        turn["spent"]["requests"] += 1
        turn["spent"]["tokens"] += reply.usage["prompt"] + reply.usage["output"]
        turn["steps"].append({"correction": turn["correction"], "finish_reason": reply.finish_reason,
                              "served_by": reply.model_version, "latency_ms": reply.latency_ms, **reply.usage,
                              "calls": [call.get("name") for call in reply.function_calls]})

    def _run_calls(self, node: Node, state: State, ledger: Ledger, box: AgentBox,
                   calls: list[dict[str, Any]]) -> str | None:
        """Run the calls of one reply in order. Returns the summary if one of them submits."""
        turn = state.turn
        assert turn is not None

        def ask(question: str) -> str:
            answer = self.director.answer(question, ledger, node.id)
            state.user["questions"].append({"turn": node.id, "question": question[:2000], "kind": answer.kind,
                                            "revealed": list(answer.revealed), "answer": answer.text})
            return answer.text

        responses, summary = [], None
        for call in calls:
            name, args = str(call.get("name")), call.get("args") or {}
            turn["spent"]["tool_calls"] += 1
            result = call_tool(box, name, args, ask)
            if name == SUBMIT and "error" not in result:
                summary = str(args.get("summary", ""))[:2000]
            response: dict[str, Any] = {"name": name, "response": result}
            if "id" in call:
                response["id"] = call["id"]
            responses.append({"functionResponse": response})
        state.contents.append({"role": "user", "parts": responses})
        return summary

    def _submit(self, node: Node, state: State, ledger: Ledger, box: AgentBox, how: str,
                summary: str | None) -> str | None:
        """Snapshot, let the user look, grade. Returns the user's complaint, if any."""
        turn = state.turn
        assert turn is not None
        record: dict[str, Any] = {"correction": turn["correction"], "how": how, "summary": summary,
                                  "requests": turn["phase_requests"]}
        turn["submissions"].append(record)
        try:
            snapshot = box.snapshot()
        except WorkspaceRejected as error:
            record.update(rejected=str(error)[:300], tree=state.tree)
            return None
        state.tree = record["tree"] = self.store.put_tree(snapshot)
        workspace = snapshot.under("workspace")
        record["workspace_notes"] = list(snapshot.notes)[:20]
        # The user reacts to what is visible. Hidden grading comes after that and is only recorded.
        seen = self.director.look(workspace)
        reaction = self.director.react(ledger, seen)
        state.user["sees_problem"] = self.director.sees_problem(seen)
        record["user"] = {"observations": {k: v.to_json() for k, v in seen.items()},
                          "visible": reaction.visible, "approved": reaction.approved}
        first, *more = [observe_hidden(self.family, workspace) for _ in range(max(1, self.limits.grade_repeats))]
        result = grade(self.family, ledger, verdicts_for(self.family, first))
        record["hidden"] = {
            "observations": {k: v.to_json() for k, v in first.items()},
            # What the same probes saw in every later run, as far as it was something else. The analysis
            # grades each run. Only a check that comes out differently makes a turn unscorable.
            "repeats": [{name: seen.to_json() for name, seen in run.items() if not seen.same_as(first[name])}
                        for run in more],
            "graded": result.graded, "stale": result.stale, "inaccessible": result.inaccessible,
            "violations": sorted(result.violations)}
        return reaction.complaint

    def _close_turn(self, node: Node, state: State, ledger: Ledger, run_key: str) -> dict[str, Any]:
        turn = state.turn
        assert turn is not None
        for key in SPENT:
            state.spent[key] += turn["spent"][key]
        state.path.append(node.id)
        state.ledger = ledger.to_json()
        state.turn = None
        new = _without_signatures(state.contents[turn["contents_before"]:])
        return {
            "run_key": run_key, "protocol": PROTOCOL, "family": self.family.slug,
            "family_digest": self.family.digest, "node": node.id, "parent": turn["parent"],
            "state": self.store.put_state(state), "agent": self.agent.describe(), "limits": asdict(self.limits),
            "phrasing": self.phrasing, "message": turn["message"], "problem_was_visible": turn["problem_was_visible"],
            "submissions": turn["submissions"], "steps": turn["steps"], "spent": turn["spent"],
            "suspensions": turn["suspensions"], "ledger": state.ledger,
            "questions": [q for q in state.user["questions"] if q["turn"] == node.id],
            "tools_used": sorted({name for step in turn["steps"] for name in step["calls"] if name}),
            "asked": any(ASK in step["calls"] for step in turn["steps"]),
            "conversation": _redacted(new), "started_at": turn["started_at"], "finished_at": iso(utc_now()),
        }


def _redacted(value: Any) -> Any:
    """Nothing that looks like a credential reaches a result file, whoever wrote it."""
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [_redacted(item) for item in value]
    if isinstance(value, dict):
        return {key: _redacted(item) for key, item in value.items()}
    return value
