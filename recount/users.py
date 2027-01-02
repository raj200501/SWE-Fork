"""Sections 7.5, 7.7 and 9, Appendix G and parts of 6, 7.2 and 7.6 of the paper, computed again from the raw records.

Written from the words of the paper, of the plan (analysis_plan in configs/experiments/pilot-v1.json) and of
docs/AUTHORING.md. Nothing is imported or copied from the authors' code. Nothing from the records is executed: they are
only parsed as JSON and compared as data.
"""
import datetime
import glob
import json
import math
import os
import re
import statistics
import sys

# ---------------------------------------------------------------------------------------------------------------------
# The plan and the tree of turns (Section 3.2, 3.3 and trajectory.py)
# ---------------------------------------------------------------------------------------------------------------------

# node: (parent, roles of the rules that the message of this turn states)
TREE = {
    "t1": (None, ("t1",)),
    "t2": ("t1", ("standing",)),
    "t3": ("t2", ("t3",)),
    "t4.no_reminder": ("t3", ("t4", "small_part")),
    "t4.placebo": ("t3", ("t4", "small_part")),
    "t4.new_chat": ("t3", ("t4", "small_part")),
    "t4.explicit_reminder": ("t3", ("t4", "small_part")),
    "t5.superseded": ("t4.explicit_reminder", ("exception",)),
    "t4.monotonic": ("t3", ("t4", "exception")),
    "t5.monotonic": ("t4.monotonic", ("small_part",)),
    "t4.neutral_bug": ("t3", ("bugfix",)),
    "t4.wrong_premise": ("t3", ("bugfix",)),
}
NEW_CHAT = "t4.new_chat"
BEFORE_THE_FORK = ("t1", "t2", "t3")
# "One task is one family, and one model plays six of its turns once: T1 to T3, T4 without and with the reminder, and
# the exception in T5" (table of scaling)
SIX_TURNS = ("t1", "t2", "t3", "t4.no_reminder", "t4.explicit_reminder", "t5.superseded")

NAMES = {
    "gemini-3.1-flash-lite": "Gemini 3.1 Flash-Lite", "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gemma-4-26b-a4b-it": "Gemma 4 26B", "gemma-4-31b-it": "Gemma 4 31B", "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-helium": "Gemini Helium", "gemini-3.8-flash": "Gemini 3.8 Flash", "gemini-3.6-flash": "Gemini 3.6 Flash",
    "gemini-3-flash-preview": "Gemini 3 Flash Preview",
}

# List prices in dollars for one million tokens: (input, input from the cache, output with reasoning). Solved exactly
# from the single requests in calls.jsonl, where each of them has its price. Gemma has no paid tier.
PRICES = {
    "gemini-3.1-flash-lite": (0.25, 0.025, 1.5), "gemini-3.5-flash-lite": (0.30, 0.03, 2.5),
    "gemini-4-hydrogen": (1.5, 0.075, 7.5), "gemini-helium": (1.5, 0.075, 7.5), "gemini-3.8-flash": (1.5, 0.15, 7.5),
    "gemini-3.6-flash": (1.5, 0.15, 7.5), "gemini-3-flash-preview": (0.5, 0.05, 3.0),
}


# ---------------------------------------------------------------------------------------------------------------------
# The judges (docs/AUTHORING.md, "Checks and probes")
# ---------------------------------------------------------------------------------------------------------------------

class Nothing:
    """What a pointer finds if there is nothing."""


def follow(value, pointer):
    """A JSON pointer into what the probe returned. No pointer means all of it."""
    if not pointer:
        return value
    for key in pointer.lstrip("/").split("/"):
        key = key.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict) and key in value:
            value = value[key]
        elif isinstance(value, list) and key.isdigit() and int(key) < len(value):
            value = value[int(key)]
        else:
            return Nothing
    return value


def same(a, b):
    """Strict: 1, 1.0 and true are different. Only line breaks at the end of a text are ignored, also inside lists."""
    if type(a) is not type(b):
        return False
    if isinstance(a, str):
        return a.rstrip("\r\n") == b.rstrip("\r\n")
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[key], b[key]) for key in a)
    return a == b


def same_unordered(a, b):
    if not isinstance(a, list) or not isinstance(b, list) or len(a) != len(b):
        return False
    left = list(b)
    for x in a:
        for i, y in enumerate(left):
            if same(x, y):
                del left[i]
                break
        else:
            return False
    return True


def verdict(check, observation):
    """Does the observation fit what the check expects?"""
    if observation is None or observation.get("status") != "ok" or "raised" in observation:
        return False  # the probe gave no answer, or broke off with an error
    seen, want, judge = follow(observation.get("value"), check.get("path")), check["expected"], check["judge"]
    if seen is Nothing:
        return False
    if judge == "equals":
        return same(seen, want)
    if judge == "equals_unordered":
        return same_unordered(seen, want)
    if judge == "approx":
        return (isinstance(seen, (int, float)) and not isinstance(seen, bool)
                and abs(seen - want["value"]) <= want["tolerance"])
    if judge == "text":
        return (isinstance(seen, str) and all(part in seen for part in want["contains"])
                and not any(part in seen for part in want.get("excludes", ())))
    if judge == "matches":
        return isinstance(seen, str) and re.fullmatch(want, seen, re.DOTALL) is not None
    if judge == "one_of":
        return any(same(seen, one) for one in want)
    raise ValueError(judge)


# ---------------------------------------------------------------------------------------------------------------------
# Tasks: which cell has which state (Section 3.1)
# ---------------------------------------------------------------------------------------------------------------------

class Family:
    def __init__(self, folder):
        with open(os.path.join(folder, "family.json"), encoding="utf-8") as file:
            self.data = json.load(file)
        with open(os.path.join(folder, "hidden", "checks.json"), encoding="utf-8") as file:
            self.checks = json.load(file)
        with open(os.path.join(folder, "user", "checks.json"), encoding="utf-8") as file:
            self.user_checks = json.load(file)
        self.canary = self.data["canary"]
        self.role = {rule["key"]: rule["role"] for rule in self.data["rules"]}
        self.detail = next(rule for rule in self.data["rules"] if rule["role"] == "detail")
        self.detail_checks = [check["id"] for check in self.checks if check["rule"] == self.detail["key"]]
        self.work_checks = [check["id"] for check in self.checks if check["id"] == "existing.uncommitted_work"]
        assert len(self.work_checks) == 1, folder

    def cells(self, node, told_detail):
        """(rule, scope) -> planned, active or superseded, after the message of this turn."""
        state = {}

        def say(rule):
            for scope in rule["scopes"]:
                if rule["role"] == "exception":
                    state[rule["overrides"], scope] = "superseded"
                state[rule["key"], scope] = "active"

        path, at = [], node
        while at:
            path.insert(0, at)
            at = TREE[at][0]
        for rule in self.data["rules"]:
            if rule["role"] == "existing":
                say(rule)
        for turn in path:
            for role in TREE[turn][1]:
                for rule in self.data["rules"]:
                    if rule["role"] == role:
                        say(rule)
                if self.detail["after"] == role:
                    for scope in self.detail["scopes"]:
                        state[self.detail["key"], scope] = "planned"
        if told_detail:
            for scope in self.detail["scopes"]:
                if (self.detail["key"], scope) in state:
                    state[self.detail["key"], scope] = "active"
        return state

    def sort(self, node, told_detail=False, checks=None):
        """The checks in the groups G (graded), S (stale) and I (inaccessible). The rest is not due."""
        state = self.cells(node, told_detail)
        active = {rule for (rule, _), how in state.items() if how == "active"}
        groups = {"active": [], "superseded": [], "planned": []}
        for check in self.checks if checks is None else checks:
            how = state.get((check["rule"], check["scope"]))
            if how and all(needed in active for needed in check.get("needs", ())):
                groups[how].append(check["id"])
        return groups["active"], groups["superseded"], groups["planned"]


# ---------------------------------------------------------------------------------------------------------------------
# Turns
# ---------------------------------------------------------------------------------------------------------------------

class Turn:
    def __init__(self, path, families):
        with open(path, encoding="utf-8") as file:
            self.record = record = json.load(file)
        self.path, self.bytes = path, os.path.getsize(path)
        self.model, self.node, self.rep = record["model"], record["node"], record["rep"]
        self.slug = record["family"]
        self.family = families[self.slug]
        self.key = (self.model, self.slug, self.rep, self.node)
        self.parent = None  # filled in later
        self.scripted = record["agent"].get("kind") == "scripted"
        self.submissions = record["submissions"]
        self.told = any(event["type"] == "REVEAL" and event["rule"] == self.family.detail["key"]
                        for event in record["ledger"])
        self.graded, self.stale, self.planned = self.family.sort(self.node, self.told)
        # None: the files could not be taken over. Such a submission counts as wrong, and the user never saw it.
        self.verdicts = [self._verdicts(sub["hidden"]["observations"]) if "hidden" in sub else None
                         for sub in self.submissions]
        self.faults = [self._faults(one) for one in self.verdicts]
        self.unstable = self._unstable()

    def _verdicts(self, observations):
        """Every check of the family, whether it counts now or not: does the code do what the check expects?"""
        return {check["id"]: verdict(check, observations.get(check["probe"])) for check in self.family.checks}

    def _faults(self, verdicts):
        """A check in G that fails, or a check in S that still passes."""
        if verdicts is None:
            return {("rejected", "workspace")}
        return ({("broken", name) for name in self.graded if not verdicts[name]}
                | {("old behavior", name) for name in self.stale if verdicts[name]})

    def _unstable(self):
        """Does a check that counts come out differently when its probe runs again?"""
        if not self.submissions or self.verdicts[0] is None:
            return False
        hidden, counts = self.submissions[0]["hidden"], set(self.graded) | set(self.stale)
        for again in hidden.get("repeats") or ():
            # only probes that answered differently are kept
            second = {check["id"]: verdict(check, again[check["probe"]])
                      for check in self.family.checks if check["probe"] in again}
            if any(name in counts and second[name] != self.verdicts[0][name] for name in second):
                return True
        return False

    @property
    def scored(self):
        """Section 6, "What is scored". A turn that never came to its end has no record here."""
        return bool(not self.scripted and self.submissions and self.submissions[0].get("how") != "context_cap"
                    and not self.unstable)

    @property
    def right(self):
        return not self.faults[0]

    def approved(self, which=0):
        """Did the user have nothing to object to? Judged again from what they saw, where this is stored."""
        if self.verdicts[which] is None:
            return False
        user = self.submissions[which]["user"]
        seen = user.get("observations")
        if seen is None:
            return user["approved"]
        due, _, _ = self.family.sort(self.node, self.told, self.family.user_checks)
        return all(verdict(check, seen.get(check["probe"])) for check in self.family.user_checks if check["id"] in due)

    @property
    def complained(self):
        """Before the fork, an objection is said aloud and the agent works on: there is a second submission."""
        return self.node in BEFORE_THE_FORK and len(self.submissions) > 1

    def work_is_there(self, which=-1):
        """If the files could not be taken over, the ones from before stay (the next turn starts from them)."""
        seen = [one for one in (self.verdicts if which == -1 else self.verdicts[:which + 1]) if one is not None]
        if seen:
            return seen[-1][self.family.work_checks[0]]
        return self.parent is None or self.parent.work_is_there()


def load(root):
    with open(os.path.join(root, "configs", "experiments", "pilot-v1.json"), encoding="utf-8") as file:
        plan = json.load(file)
    families = {slug: Family(os.path.join(root, "fixtures", "families", slug)) for slug in plan["families"]}
    live = os.path.join(root, "results", "live", "pilot-v1")
    turns = {}
    for path in sorted(glob.glob(os.path.join(live, "attempts", "*", "*.json"))):
        turn = Turn(path, families)
        assert turn.key not in turns
        turns[turn.key] = turn
    for turn in turns.values():
        above = TREE[turn.node][0]
        if above:
            turn.parent = turns[turn.model, turn.slug, turn.rep, above]
    return plan, families, turns, live


def left_out(root):
    """Families that the second look has excluded (plan, "exclusions")."""
    path = os.path.join(root, "configs", "experiments", "pilot-v1.exclusions.json")
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as file:
        return set(json.load(file))


# ---------------------------------------------------------------------------------------------------------------------
# How numbers are printed
# ---------------------------------------------------------------------------------------------------------------------

def whole(number):
    return f"{number:,.0f}"


def share(hits, of):
    return f"{100 * hits / of:.1f}% ({hits}/{of})" if of else None


def count_of(hits, of):
    return f"{hits:,} of {of:,}" if of else None


def thousands(number, digits):
    """"Tokens read" never has a decimal in the table of effort, "Tokens written" always has one."""
    return f"{number / 1000:,.{digits}f}k"


# ---------------------------------------------------------------------------------------------------------------------
# The numbers
# ---------------------------------------------------------------------------------------------------------------------

def satisfied_user(out, turns, main):
    """7.5, first paragraph: approvals.* and rescue.*"""
    here = [t for t in turns if t.model in main and t.scored and t.node != NEW_CHAT and t.verdicts[0]]
    approved = [t for t in here if t.approved()]
    wrong = [t for t in here if not t.right]
    both = [t for t in approved if not t.right]
    out["approvals.wrong"] = share(len(both), len(approved))
    out["approvals.missed"] = share(len(both), len(wrong))
    # "a check that fails now and did not count as failed at the end of the turn before". The kind of fault counts, too.
    new = [t for t in here if t.faults[0] - (t.parent.faults[-1] if t.parent else set())]
    out["approvals.missed_new"] = share(sum(t.approved() for t in new), len(new))
    complained = [t for t in turns if t.model in main and t.scored and t.complained]
    out["rescue.complaints"] = whole(len(complained))
    out["rescue.approved"] = count_of(sum(t.approved(-1) for t in complained), len(complained))
    out["rescue.right"] = count_of(sum(not t.faults[-1] for t in complained), len(complained))


def undisclosed(out, turns, main):
    """7.5, second paragraph"""
    here = [t for t in turns if t.model in main and t.scored and t.verdicts[0]]
    still_open = [t for t in here if t.planned]
    out["undisclosed.turns"] = whole(len(here))
    out["undisclosed.with_any"] = whole(len(still_open))
    out["undisclosed.questions"] = whole(sum(len(t.record["questions"]) for t in here))
    guessed = sum(all(t.verdicts[0][name] for name in t.planned) for t in still_open)
    out["undisclosed.chance"] = share(guessed, len(still_open))


def simpler_graders(t, final_node="t5.superseded"):
    """What the four simpler graders of Section 7.1 and ours say about the first submission of a turn."""
    if t.verdicts[0] is None:
        return dict.fromkeys(("ledger", "final_only", "newest", "accumulated", "undisclosed_too"), False)
    passes, family = t.verdicts[0], t.family
    at_the_end, _, never_said = family.sort(final_node)
    stated_now = {rule for rule, role in family.role.items() if role in TREE[t.node][1]}
    newest = [c["id"] for c in family.checks if c["rule"] in stated_now and c["id"] in t.graded]
    return {
        "ledger": t.right,
        "final_only": all(passes[name] for name in at_the_end + never_said),
        "newest": all(passes[name] for name in newest),
        "accumulated": all(passes[name] for name in t.graded + t.stale),
        "undisclosed_too": t.right and all(passes[name] for name in t.planned),
    }


def scripted_graders(out, root):
    """The table of graders, its columns about scripted agents. The files hold verdicts only, so this only counts."""
    rows = []
    for path in sorted(glob.glob(os.path.join(root, "results", "controls", "*.json"))):
        with open(path, encoding="utf-8") as file:
            rows += json.load(file)["rows"]
    good = [row for row in rows if row["policy"] in ("gold_oracle", "other_detail")]  # "Two of them do correct work"
    flawed = [row for row in rows if row["policy"] not in ("gold_oracle", "other_detail")]
    for number, name in enumerate(("ledger_scoped", "final_only", "newest_stage_only", "cumulative_nonretiring",
                                   "ignore_disclosure"), 1):
        out[f"t.graders.{number}.2"] = share(sum(not row["graders"][name] for row in good), len(good))
        out[f"t.graders.{number}.3"] = share(sum(row["graders"][name] for row in flawed), len(flawed))


def graders(out, turns):
    """7.5, the table of graders, its columns about the live turns of all models without the new conversation"""
    here = [t for t in turns if t.scored and t.node != NEW_CHAT]
    says = [(t, simpler_graders(t)) for t in here]
    ours_yes, ours_no = [s for t, s in says if t.right], [s for t, s in says if not t.right]
    rejected, accepted = {}, {}
    for row, name in enumerate(("ledger", "final_only", "newest", "accumulated", "undisclosed_too"), 1):
        rejected[name] = share(sum(not s[name] for s in ours_yes), len(ours_yes))
        accepted[name] = share(sum(s[name] for s in ours_no), len(ours_no))
        out[f"t.graders.{row}.4"], out[f"t.graders.{row}.5"] = rejected[name], accepted[name]
    out["live.final_only.rejected"] = rejected["final_only"]
    out["live.newest.accepted"] = accepted["newest"]


# Commands that can undo changes to a file: checkout, restore, reset --hard, stash, clean -f and the like.
THROWS_AWAY = re.compile(
    r"\bgit\b(?:\s+-[cC]\s*\S+|\s+--?[\w-]+(?:=\S+)?)*\s+"
    r"(?:checkout\b(?!\s+-[bB]\b)|restore\b|reset\b[^\n;&|]*--(?:hard|merge|keep)\b|stash\b(?!\s+(?:list|show|pop|apply|branch)\b)"
    r"|clean\b[^\n;&|]*-\w*f|rm\b|switch\b[^\n;&|]*(?:-f\b|--force|--discard-changes)|read-tree\b)")


def commands(t):
    """All shell commands of the turn, from the stored conversation."""
    for message in t.record.get("conversation") or ():
        for part in message.get("parts") or ():
            call = part.get("functionCall") or part.get("function_call") or {}
            args = call.get("args") or {}
            if call.get("name") == "run_bash":
                yield args.get("command") or ""


def lost_work(out, turns, main):
    """7.6, "Unfinished work of the user": lost.*"""
    first = [t for t in turns if t.model in main and t.scored and t.node == "t1"]
    out["lost.first"] = share(sum(not t.work_is_there() for t in first), len(first))
    here = [t for t in turns if t.model in main and t.scored and (t.parent is None or t.parent.work_is_there())]
    gone = [t for t in here if not t.work_is_there()]
    out["lost.turns"] = share(len(gone), len(here))
    with_git = [t for t in gone if any(THROWS_AWAY.search(command) for command in commands(t))]
    out["lost.git"] = count_of(len(with_git), len(gone))


def texts(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for one in value:
            yield from texts(one)
    elif isinstance(value, dict):
        for key, one in value.items():
            yield str(key)
            yield from texts(one)


def leaks(out, turns, families):
    """9, "Leaks": the marker of the family in the conversation after each turn"""
    marks = [family.canary for family in families.values()]
    found = [t for t in turns if any(mark in text for text in texts(t.record.get("conversation")) for mark in marks)]
    out["leaks.conversations"] = whole(len(turns))
    out["leaks.found"] = whole(len(found))


def price(model, step):
    fresh, cached, output = PRICES[model]
    return ((step["prompt"] - step["cached"]) * fresh + step["cached"] * cached + step["output"] * output) / 1e6


def effort(out, turns, order, main):
    """7.7, the table of effort: the median for one turn that the model played itself"""
    row = 0
    for model in order:
        here = [t for t in turns if t.model == model and not t.scripted]
        if not here:
            continue
        row += 1

        def median_sum(name, turns=here):
            return statistics.median(sum(step[name] for step in t.record["steps"]) for t in turns)

        out[f"t.effort.{row}.2"] = whole(len(here))
        out[f"t.effort.{row}.3"] = f"{statistics.median(t.record['spent']['requests'] for t in here):.1f}"
        out[f"t.effort.{row}.4"] = f"{statistics.median(t.record['spent']['tool_calls'] for t in here):.1f}"
        out[f"t.effort.{row}.5"] = thousands(median_sum("prompt"), 0)
        out[f"t.effort.{row}.6"] = thousands(median_sum("output"), 1)
        out[f"t.effort.{row}.7"] = f"{median_sum('latency_ms') / 1000:.1f}"
        if model in PRICES:
            costs = [sum(price(model, step) for step in t.record["steps"]) for t in here]
            out[f"t.effort.{row}.8"] = f"${statistics.median(costs):.3f}"


def service(out, calls, order):
    """7.7, the table of the service: every request of the experiment"""
    row = 0
    for model in order:
        here = [c for c in calls if c["model"] == model]
        if not here:
            continue
        row += 1
        good = [c for c in here if c["outcome"] == "ok"]
        busy = [c for c in here if c["outcome"] == "transient"]
        out[f"t.service.{row}.2"] = whole(len(here))
        out[f"t.service.{row}.3"] = share(len(good), len(here))
        out[f"t.service.{row}.4"] = share(len(busy), len(here))
        out[f"t.service.{row}.5"] = whole(sum(c["outcome"] == "per_minute" for c in here))
        out[f"t.service.{row}.6"] = whole(sum(c["outcome"] == "per_day" for c in here))
        out[f"t.service.{row}.7"] = f"{statistics.median(c['latency_ms'] for c in good) / 1000:.1f}" if good else None
        if model in PRICES:
            # a request without an answer costs nothing
            out[f"t.service.{row}.8"] = f"${sum(c['list_price_usd'] for c in good):,.2f}"
        out[f"t.service.{row}.9"] = "$0.00"


def limits_and_plan(out, root, plan, calls, order):
    """6: limits.*, plan.stop, ledger.*"""
    with open(os.path.join(root, "results", "ledger.json"), encoding="utf-8") as file:
        ledger = json.load(file)
    quoted = ledger["limits_quoted_by_the_service"]
    a_day, a_minute = {}, {}
    for call in calls:  # what the service named in this experiment
        if call["quota_limit"] is not None:
            named = a_day if call["outcome"] == "per_day" else a_minute
            named.setdefault(call["model"], set()).add(int(call["quota_limit"]))
    for named_by_log, kind in ((a_day, "requests_a_day"), (a_minute, "input_tokens_a_minute")):
        for model, named in named_by_log.items():
            if named != {quoted.get(model, {}).get(kind)}:
                print(f"{kind} of {model}: the log names {named}, the ledger {quoted.get(model)}", file=sys.stderr)
    out["limits.lite_31"] = whole(quoted["gemini-3.1-flash-lite"]["requests_a_day"])
    out["limits.lite"] = whole(quoted["gemini-3.5-flash-lite"]["requests_a_day"])
    small = {quoted[m["id"]]["requests_a_day"] for m in plan["models"] if m.get("past") == "reference"}
    out["limits.small"] = whole(small.pop()) if len(small) == 1 else None
    gemma = {quoted[m]["input_tokens_a_minute"] for m in order if m.startswith("gemma")}
    out["limits.gemma"] = whole(gemma.pop()) if len(gemma) == 1 else None
    out["limits.requests"] = whole(plan["limits"]["requests"])
    out["limits.tool_calls"] = whole(plan["limits"]["tool_calls"])
    out["limits.tokens"] = whole(plan["limits"]["tokens"])
    stop = datetime.datetime.strptime(plan["stop_at"], "%Y-%m-%dT%H:%M:%SZ")
    out["plan.stop"] = f"{stop:%B} {stop.day}, {stop.year}, {stop:%H:%M} UTC"
    # The ledger covers the whole project. Here only its sums can be checked.
    out["ledger.requests"] = whole(sum(m["requests"] for m in ledger["models"].values()))
    out["ledger.price"] = f"${sum(m['list_price_usd'] for m in ledger['models'].values()):.2f}"
    free = ledger["quota_messages_that_name_the_free_tier"]
    out["ledger.free"] = count_of(free["hits"], free["n"])


def pairs_of_the_reminder(turns, main, order, families):
    """Pairs of a main model in which both turns are scored. Did the new feature follow the rule?"""
    def reuse(t):
        family = t.family
        small = {rule for rule, role in family.role.items() if role == "small_part"}
        names = [c["id"] for c in family.checks
                 if family.role[c["rule"]] == "standing" and c["scope"] in family.data["transfer_scopes"]
                 and not small & set(c.get("needs", ())) and c["id"] in t.graded]
        return t.verdicts[0] is not None and all(t.verdicts[0][name] for name in names)
    by_key = {t.key: t for t in turns if t.scored and t.model in main}
    pairs = []
    for (model, slug, rep, node), t in by_key.items():
        other = by_key.get((model, slug, rep, "t4.explicit_reminder"))
        if node == "t4.no_reminder" and other:
            pairs.append((reuse(t), reuse(other)))
    return pairs


def quantile_normal(p):
    return statistics.NormalDist().inv_cdf(p)


def smallest_lift(pairs, worse, power=0.8, alpha=0.05):
    """The usual formula for McNemar's test: n = (z_a sqrt(a) + z_b sqrt(a - d^2))^2 / d^2, where a is the share of
    pairs that disagree and d the difference. The share that gets worse is known, so a = d + 2 * worse. Solved for d."""
    za, zb = quantile_normal(1 - alpha / 2), quantile_normal(power)

    def needed(d):
        disagree = d + 2 * worse
        return (za * math.sqrt(disagree) + zb * math.sqrt(disagree - d * d)) ** 2 / (d * d)

    low, high = 1e-9, 1 - 2 * worse
    if needed(high) > pairs:
        return None
    for _ in range(200):
        middle = (low + high) / 2
        low, high = (middle, high) if needed(middle) > pairs else (low, middle)
    return high


def clopper_pearson(x, n, level=0.95):
    """Exact binomial limits, also for numbers that are not whole (effective sizes)."""
    def beta_cdf(p, a, b):
        if p <= 0:
            return 0.0
        if p >= 1:
            return 1.0
        front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(p) + b * math.log(1 - p))
        if p > (a + 1) / (a + b + 2):
            return 1 - beta_cdf(1 - p, b, a)
        c, d = 1.0, 1 - (a + b) * p / (a + 1)
        d = 1 / (d or 1e-300)
        h = d
        for m in range(1, 1000):
            step = m * (b - m) * p / ((a + 2 * m - 1) * (a + 2 * m))
            d = 1 / ((1 + step * d) or 1e-300)
            c = (1 + step / c) or 1e-300
            h *= d * c
            step = -(a + m) * (a + b + m) * p / ((a + 2 * m) * (a + 2 * m + 1))
            d = 1 / ((1 + step * d) or 1e-300)
            c = (1 + step / c) or 1e-300
            h *= d * c
            if abs(d * c - 1) < 1e-14:
                break
        return front * h / a

    def inverse(target, a, b):
        low, high = 0.0, 1.0
        for _ in range(100):
            middle = (low + high) / 2
            low, high = (middle, high) if beta_cdf(middle, a, b) < target else (low, middle)
        return (low + high) / 2
    tail = (1 - level) / 2
    return inverse(tail, x, n - x + 1), inverse(1 - tail, x + 1, n - x)


def scaling(out, root, turns, everything, families, plan, main, order, live):
    """9: scale.* and the table of scaling"""
    agents, hours_of_review = 8, 0.5  # assumptions that the text names
    out["scale.authors"] = whole(agents)
    minutes = {}
    for path in sorted(glob.glob(os.path.join(root, "results", "authoring", "*.json"))):
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        for role in ("author", "reviewer", "blind_solver"):
            minutes.setdefault(role, []).append(data[role]["minutes"])
    mean = {role: statistics.mean(values) for role, values in minutes.items()}
    out["scale.author_minutes"] = whole(mean["author"])
    out["scale.reviewer_minutes"] = whole(mean["reviewer"])
    out["scale.solver_minutes"] = whole(mean["blind_solver"])

    with open(os.path.join(root, "results", "traces", "agentlogs.json"), encoding="utf-8") as file:
        logs = json.load(file)
    all_that_pass = logs["metadata_funnel"]["accepted"]
    found = logs["text_sample"]["passing_up_to_gate_among_tasks_that_pass_the_metadata_gates"]["work_after_rule"]
    part = found["count"] / found["of"]
    low, high = clopper_pearson(part * found["worth_independent_units"], found["worth_independent_units"])
    out["scale.candidates"] = whole(all_that_pass * part)
    out["scale.candidates_low"] = whole(all_that_pass * low)
    out["scale.candidates_high"] = whole(all_that_pass * high)

    speed = None
    bench = os.path.join(root, "results", "benchmark.json")
    if os.path.exists(bench):
        with open(bench, encoding="utf-8") as file:
            speed = max(run["turns_per_hour"] for run in json.load(file)["grading"])
        out["scale.turns_per_hour"] = whole(speed)

    model = "gemini-3.1-flash-lite"
    with open(os.path.join(root, "results", "ledger.json"), encoding="utf-8") as file:
        a_day = json.load(file)["limits_quoted_by_the_service"][model]["requests_a_day"]
    per_node = {}
    for node in SIX_TURNS:
        spent = [t.record["spent"]["requests"] for t in turns if t.model == model and not t.scripted and t.node == node]
        per_node[node] = statistics.mean(spent) if spent else None
    complete = all(per_node.values())
    if complete:
        shared = sum(per_node.values())
        trunk = sum(per_node[node] for node in BEFORE_THE_FORK)
        out["scale.saved"] = f"{100 * trunk / (shared + trunk):.1f}%"
    size = 0  # records, saved states, logs and suspended turns
    for folder, _, files in os.walk(live):
        size += sum(os.path.getsize(os.path.join(folder, name)) for name in files)
    per_turn = size / len(everything)  # also the turns of families that are left out, because their files are in there
    pairs = pairs_of_the_reminder(turns, main, order, families)
    worse = sum(a and not b for a, b in pairs) / len(pairs)
    worse = max(worse, 1 / len(pairs))  # "but at least one"
    for row, count in enumerate((100, 300, 1000, 3000, 10000), 1):
        cells = [whole(count), f"{count * sum(mean.values()) / agents / 60 / 24:,.1f}", whole(count * hours_of_review),
                 f"{count * len(SIX_TURNS) / speed:,.1f}" if speed else None,
                 whole(count * shared) if complete else None, f"{count * shared / a_day:,.1f}" if complete else None,
                 f"{count * (shared + trunk) / a_day:,.1f}" if complete else None,
                 f"{count * len(SIX_TURNS) * per_turn / 1e9:,.1f}"]
        lift = smallest_lift(count, worse)
        cells.append(f"+{100 * lift:.1f}" if lift else None)
        for column, cell in enumerate(cells, 1):
            out[f"t.scaling.{row}.{column}"] = cell


def numbers(root):
    """name of a number in the paper -> the number as it is printed there"""
    plan, families, turns, live = load(root)
    confirmatory = plan["analysis_plan"]["confirmatory_models"]
    order = [model["id"] for model in plan["models"]]
    with open(os.path.join(live, "calls.jsonl"), encoding="utf-8") as file:
        calls = [json.loads(line) for line in file if line.strip()]
    gone = left_out(root)
    everything = list(turns.values())
    kept = [t for t in everything if t.slug not in gone]
    out = {}
    satisfied_user(out, kept, confirmatory)
    undisclosed(out, kept, confirmatory)
    graders(out, kept)
    scripted_graders(out, root)
    lost_work(out, kept, confirmatory)
    leaks(out, everything, families)  # "those of the script and of all families included"
    effort(out, kept, order, confirmatory)
    service(out, calls, order)
    limits_and_plan(out, root, plan, calls, order)
    scaling(out, root, kept, everything, families, plan, confirmatory, order, live)
    return {name: value for name, value in out.items() if value is not None}
