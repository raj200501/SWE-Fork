"""Section 5.1 and Appendix F of the paper and docs/TRACE_FUNNEL.md, counted again from the public conversations.

The first version was written from the words of the texts alone. This one also uses definitions that the text only
mentions, and says so. Lines marked TEXT follow the words of the text where the authors' code once missed something.
Since then that code has been corrected, and both agree.

The audit needs only the repository. Everything else needs duckdb and the downloads (`python -m swefork.traces all`).
Each finished piece leaves only counts and flags in <work folder>/recount, never text or names, so that a run that was
stopped goes on from there.
"""
import collections
import datetime
import functools
import glob
import hashlib
import html
import itertools
import json
import math
import os
import random
import re
import sys


class Folders:
    """Where things are. `numbers` fills this in."""
    data = pieces = source = None


def cached(name, work):
    path = os.path.join(Folders.pieces, name + ".json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    found = work()
    os.makedirs(Folders.pieces, exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as handle:
        json.dump(found, handle)
    os.replace(path + ".new", path)
    return found


# ---------------------------------------------------------------- statistics

def betainc(a, b, x):
    """Regularized incomplete beta function, by its continued fraction (Lentz)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    if x > (a + 1) / (a + b + 2):
        return 1.0 - betainc(b, a, 1 - x)
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)) / a
    tiny = 1e-300
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1)
    d = 1.0 / (d if abs(d) > tiny else tiny)
    value = d
    for m in range(1, 20000):
        for step in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
                     -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1.0 + step * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + step / c
            c = c if abs(c) > tiny else tiny
            change = c * d
            value *= change
        if abs(change - 1) < 1e-15:
            break
    return front * value


def bisect(function, target, low, high):
    for _ in range(200):
        middle = (low + high) / 2
        if function(middle) < target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def beta_quantile(p, a, b):
    return bisect(lambda x: betainc(a, b, x), p, 0.0, 1.0)


def t_quantile(p, df):
    """For p above one half."""
    return bisect(lambda t: 1 - betainc(df / 2, 0.5, df / (df + t * t)) / 2, p, 0.0, 1000.0)


def exact(x, n, level=0.95):
    """Clopper and Pearson, also for numbers that are not whole."""
    tail = (1 - level) / 2
    low = 0.0 if x <= 0 else beta_quantile(tail, x, n - x + 1)
    high = 1.0 if x >= n else beta_quantile(1 - tail, x + 1, n - x)
    return low, high


def clustered(pairs):
    """Korn and Graubard (1998): exact limits for as many independent units as would tell as much as these clusters do.

    `pairs` holds (hits, size) for every cluster. The degrees of freedom are the effective number of clusters minus one.
    """
    pairs = [(y, m) for y, m in pairs if m]
    n, x, groups = sum(m for _, m in pairs), sum(y for y, _ in pairs), len(pairs)
    p = x / n
    effective_groups = n * n / sum(m * m for _, m in pairs)
    variance = groups / (groups - 1) * sum((y - p * m) ** 2 for y, m in pairs) / (n * n)
    worth = n if variance <= 0 or p in (0, 1) else min(n, p * (1 - p) / variance)
    worth *= (t_quantile(0.975, n - 1) / t_quantile(0.975, effective_groups - 1)) ** 2
    worth = min(n, worth)
    low, high = exact(p * worth, worth)
    return {"count": x, "of": n, "share": p, "low": low, "high": high, "clusters": groups, "worth": worth}


def mover(parts):
    """Share of a mixture of groups: [(weight, hits, judged)]. The distances to the exact limits are combined."""
    whole = sum(w for w, _, _ in parts)
    point = sum(w / whole * x / n for w, x, n in parts)
    down = up = 0.0
    for w, x, n in parts:
        low, high = exact(x, n)
        down += (w / whole * (x / n - low)) ** 2
        up += (w / whole * (high - x / n)) ** 2
    return point, point - math.sqrt(down), point + math.sqrt(up)


def kappa(pairs):
    n = len(pairs)
    same = sum(a == b for a, b in pairs) / n
    one, two = collections.Counter(a for a, _ in pairs), collections.Counter(b for _, b in pairs)
    chance = sum(one[k] * two[k] for k in one) / (n * n)
    return (same - chance) / (1 - chance)


# ---------------------------------------------------------------- how numbers are printed

def whole(x):
    return f"{x:,}"


def percent(x, digits=1):
    return f"{100 * x:.{digits}f}%"


def bare(x, digits=1):
    return f"{100 * x:.{digits}f}"


# ---------------------------------------------------------------- AgentLogs

METADATA = ["has_session", "one_pull_request", "two_human_requests", "typed_followup", "head_commits", "all_completed",
            "permissive_licence"]
WORDS = ["human_text_recovered", "own_words", "english", "correction", "standing_rule", "work_after_rule",
         "exception_or_revision_after_rule"]


class AgentLogs:
    def __init__(self, raw, plan):
        """`plan` is the result file. Only the revision, the seed, the lists of events and of licences come from it."""
        import duckdb
        parameters, revision = plan["parameters"], plan["dataset"]["revision"]
        self.seed, self.drawn = plan["seeds"]["row_groups"], plan["text_sample"]["row_groups"]["drawn_sha256"]
        self.base = os.path.join(raw, "risenlab__agentlogs", revision[:12])
        self.db = duckdb.connect()
        self.db.execute("set threads=2; set memory_limit='2GB'")
        self.automatic = set(parameters["automatic_events"]) | {None}
        self.undocumented = parameters["undocumented_event_counted_as_automatic"]
        self.typed = set(parameters["typed_events"])
        self.licences = set(parameters["permissive_licences"])

    def files(self, table):
        """A table can lie here twice, with more or fewer columns. Take the copy with the most data."""
        best = {}
        for path in glob.glob(f"{self.base}/{table}/*.parquet"):
            part = os.path.basename(path).split(".")[0]
            size = os.stat(path).st_blocks
            if part not in best or size > best[part][0]:
                best[part] = (size, path)
        return [path for _, path in (best[part] for part in sorted(best))]

    def rows(self, query, table):
        names = ", ".join(f"'{path}'" for path in self.files(table))
        return self.db.execute(query.format(f"read_parquet([{names}])")).fetchall()

    def metadata(self):
        """Every conversation with what the seven gates on metadata need."""
        if hasattr(self, "tasks"):
            return self.tasks
        commits = dict(self.rows("select id, head.sha from {}", "workflow_runs"))
        licences = dict(self.rows("select full_name, license from {}", "repositories"))
        sessions = collections.defaultdict(list)
        for key, index, task, state, event, run in self.rows(
                "select id, session_index, task.id, state, event.type, workflow_run.id from {}", "agent_sessions"):
            sessions[task].append((index, key, event, state == "completed", bool(run is not None and commits.get(run))))
        self.tasks = {}
        for task, repository, requests in self.rows(
                "select id, repository.full_name, [p.id for p in pull_request_artifacts] from {}", "agent_tasks"):
            own = sorted(sessions.get(task, []))
            self.tasks[task] = {"repository": repository, "pulls": len(set(requests or [])), "sessions": own,
                                "licence": licences.get(repository)}
        return self.tasks

    def human(self, event, undocumented=False):
        """A person's request. Buttons, schedules and programs are on the list of automatic events."""
        return event not in self.automatic and (undocumented or event != self.undocumented)

    def gates(self, task, undocumented=False):
        """Does the conversation pass each of the seven gates? Nothing is known about sessions that do not exist."""
        own = task["sessions"]
        asked = [event for _, _, event, _, _ in own if self.human(event, undocumented)]
        typed = self.typed | ({self.undocumented} if undocumented else set())
        return [bool(own),
                task["pulls"] == 1,
                len(asked) >= 2,
                any(event in typed for event in asked[1:]),
                bool(own) and all(commit for *_, commit in own),
                bool(own) and all(done for _, _, _, done, _ in own),
                task["licence"] in self.licences]


def funnel(rows, names):
    """`rows` holds a list of passed gates for every conversation."""
    first, fails, alone, total = collections.Counter(), collections.Counter(), collections.Counter(), 0
    for passed in rows:
        total += 1
        bad = [name for name, ok in zip(names, passed, strict=True) if not ok]
        if bad:
            first[bad[0]] += 1
        if len(bad) == 1:
            alone[bad[0]] += 1
        fails.update(bad)
    table, left = {}, total
    for name in names:
        left -= first[name]
        table[name] = {"rejected": first[name], "left": left, "fails": fails[name], "alone": alone[name]}
    return {"total": total, "passed": left, "gates": table}


def metadata_funnel(logs):
    tasks = logs.metadata()
    found = funnel((logs.gates(task) for task in tasks.values()), METADATA)
    found["if_undocumented_is_typed"] = funnel((logs.gates(task, True) for task in tasks.values()), METADATA)["passed"]
    asked = [sum(logs.human(event) for _, _, event, _, _ in task["sessions"])
             for task in tasks.values() if task["sessions"]]
    found["no_request_of_a_person"] = sum(n == 0 for n in asked)
    found["with_a_request_of_a_person"] = sum(n > 0 for n in asked)
    last = [task["licence"] for task in tasks.values() if all(logs.gates(task)[:6]) and not logs.gates(task)[6]]
    found["last_gate"] = {"none": sum(x is None for x in last), "not_recognised": sum(x == "Other" for x in last),
                          "not_permissive": sum(x not in (None, "Other") for x in last)}
    found["with_session"] = sum(bool(task["sessions"]) for task in tasks.values())
    return found


# ---------------------------------------------------------------- the audit

LABELS = ["correction", "standing_rule", "scoped_exception", "revision"]


def audit(root):
    with open(os.path.join(root, "results/traces/audit_labels.json"), encoding="utf-8") as handle:
        items = json.load(handle)["items"]
    found = {"items": len(items), "messages": {}, "kappa": {}, "same": {}, "third": {}, "reuse": {}}
    judged = [item for item in items if item["label"] != "reuse_opportunity"]
    reuse = [item for item in items if item["label"] == "reuse_opportunity"]
    # The answer that counts: what both of the first two said, if it was the same yes or no. Otherwise the third one's.
    for item in items:
        one, two = item["reader_one"], item["reader_two"]
        if one == two and one != "unclear" and item["settled"] != one:
            raise SystemExit(f"item {item['item']}: both readers agree, but the settled answer is another one")
    open_items = [item for item in items if item["reader_one"] != item["reader_two"] or item["reader_one"] == "unclear"]
    found["settled_by_third"] = len(open_items)
    found["contradictions"] = sum({item["reader_one"], item["reader_two"]} == {"yes", "no"} for item in open_items)
    found["with_unclear"] = sum("unclear" in (item["reader_one"], item["reader_two"]) for item in open_items)
    for corpus in ("agentlogs", "dataclaw"):
        for label in LABELS:
            own = [item for item in judged if item["corpus"] == corpus and item["label"] == label]
            marked = [item for item in own if item["detector"]]
            others = [item for item in own if not item["detector"]]
            found["messages"][f"{corpus}.{label}"] = {
                "marked": len(marked), "right": sum(item["settled"] == "yes" for item in marked),
                "unmarked": len(others), "missed": sum(item["settled"] == "yes" for item in others),
                "stand_for_marked": sum(item["weight"] for item in marked),
                "stand_for_unmarked": sum(item["weight"] for item in others),
                "only_one": [sum(item["reader_one"] == "yes" for item in group) for group in (marked, others)],
                "only_two": [sum(item["reader_two"] == "yes" for item in group) for group in (marked, others)]}
    for label in [*LABELS, "reuse_opportunity"]:
        own = [item for item in items if item["label"] == label]
        pairs = [(item["reader_one"], item["reader_two"]) for item in own]
        found["kappa"][label] = kappa(pairs)
        found["same"][label] = [sum(a == b for a, b in pairs), len(pairs)]
        found["third"][label] = sum(item in open_items for item in own)
    for corpus in ("agentlogs", "dataclaw"):
        own = [item for item in reuse if item["corpus"] == corpus]
        real = [item for item in own if item["rule_confirmed"]]
        found["reuse"][corpus] = {"all": [sum(i["settled"] == "yes" for i in own), len(own)],
                                  "confirmed": [sum(i["settled"] == "yes" for i in real), len(real)]}
    seen = [item for item in reuse if item["detector"]]
    rest = [item for item in reuse if not item["detector"]]
    found["reuse"]["work_seen"] = [sum(i["settled"] == "yes" for i in seen), len(seen)]
    found["reuse"]["work_not_seen"] = [sum(i["settled"] == "yes" for i in rest), len(rest)]
    return found


# ---------------------------------------------------------------- the words of the sample

# The text only says "the words behind every request", "the person's own" and "templates are removed". How the words are
# found in the logs was taken from the authors' code; the program for it is my own.
COMMENTS = {"pull_request_comment", "pull_request_comment_non_copilot_pull_request"}
REVIEWS = {"pull_request_review", "pull_request_review_non_copilot_pull_request"}
_HEAD = re.compile(r"\s*(?:<comment_id>(.*?)</comment_id>\s*)?<author>(.*?)</author>", re.S)
_NEXT = re.compile(r"<comment_(?:new|old|thread)\b|</(?:comment_thread|comment_thread_resolved|pr_reviews|pr_comments|"
                   r"comments|problem_statement)>")
_ZONE = re.compile(r"<(pr_reviews|comment_thread|comment_thread_resolved)>.*?</\1>", re.S)
_CALL = re.compile(r"(?<![\w.`/])@(?:copilot|claude|codex)\b", re.I)
_STEER = re.compile(r"<new_requirement>(.*?)</new_requirement>", re.S)
# The platform's buttons post these comments under the name of the person. They were found as texts of four or more
# words that come back word for word in several repositories. TEXT: the one on a "review comment" was missing.
_BUTTON = re.compile(
    r"(?:open a new pull request to )?apply changes based on (?:this feedback|this thread|the comments in this thread)"
    r"|(?:resolve the merge conflicts|debug workflow failures) in this pull request"
    r"|fix the code for all comments in this review (thread|comment) ?\. when a review comment includes a suggested "
    r"change, apply the suggestion exactly\. do not make changes beyond what is described in the linked review \1\.",
    re.I)
BITS = ["correction", "standing_rule", "scoped_exception", "revision", "new_work"]


def words_of_definition():
    """Which cleaning and which marks: these lists of expressions are part of the definition, so they are imported."""
    sys.dont_write_bytecode = True
    if Folders.source not in sys.path:
        sys.path.insert(0, Folders.source)
    from swefork.traces import clean, dataclaw, detect
    return clean.drop_memories, clean.own_words, clean.is_english, detect.labels_of, clean.BENCHMARK, dataclaw


def new_comments(prompt):
    """[(id, text, place, closed)] of the comments that the prompt calls new and that stand under a person's account.

    TEXT: the platform sometimes loses the closing tag. Then the comment ends at the next tag, or at the line of dashes
    that the platform puts behind everything. The code needed the closing tag, so it lost or joined such comments.
    """
    found = []
    for start in re.finditer("<comment_new>", prompt):
        head = _HEAD.match(prompt, start.end())
        author = head.group(2).strip().lower() if head else ""
        if not author.startswith("@") or author == "@copilot" or author.endswith("[bot]"):
            continue
        close, other = prompt.find("</comment_new>", head.end()), _NEXT.search(prompt, head.end())
        again = prompt.find("<comment_new>", head.end())
        closed = close >= 0 and (again < 0 or close < again)
        body = prompt[head.end():close if closed else other.start() if other else len(prompt)]
        if not closed and "\n----" in body:
            body = body[:body.rindex("\n----")]
        found.append(((head.group(1) or body).strip(), html.unescape(body).strip(), start.start(), closed))
    return found


def request_texts(event, prompt, recorded, seen):
    """(what people wrote to start this session, whether that is known, whether every comment was closed)."""
    if event in COMMENTS | REVIEWS:
        new = new_comments(prompt)
        zones = [found.span() for found in _ZONE.finditer(prompt)] if event in REVIEWS else []
        # Others talk in a pull request, too: only comments that call the agent count, and those of the review itself.
        own = [c for c in new if _CALL.search(c[1]) or any(a <= c[2] < b for a, b in zones)] or new
        texts = [text for key, text, _, _ in own if key not in seen]  # A later prompt can repeat an old comment.
        seen.update(key for key, _, _, _ in own)
        return (texts, True, all(c[3] for c in own)) if own else ([recorded or ""], bool(recorded), True)
    if recorded and recorded.strip():
        return [recorded], True, True
    parts = [found.group(1).strip() for tag in ("issue_title", "issue_description")
             if (found := re.search(f"<{tag}>(.*?)</{tag}>", prompt, re.S))]
    if not parts and (found := re.search(r"<problem_statement>(.*?)</problem_statement>", prompt, re.S)):
        parts = [found.group(1).strip()]
    text = html.unescape("\n\n".join(parts))
    return [text], bool(text.strip()), True


def describe(texts, owner, tools):
    """Of one message: own words? English? marks, stored prompt? only placeholders? other button? No text is kept."""
    drop_memories, own_words, is_english, labels_of = tools[:4]
    parts, other = [], False
    for text in texts:
        words = own_words(drop_memories(text))
        button = _BUTTON.fullmatch(re.sub(r"\s+", " ", words))
        other = other or bool(button and (button.group(1) or "").lower() == "comment")
        if words and not button and words not in parts:
            parts.append(words)
    words = "\n".join(parts)
    marks = labels_of(words)
    stored = hashlib.sha256(json.dumps([owner, words[:80]]).encode()).hexdigest()[:16] if len(words) >= 200 else None
    bits = sum(1 << n for n, label in enumerate(BITS) if label in marks)
    return [bool(words), bool(words) and is_english(words), bits, stored,
            bool(words) and not re.sub(r"\b(?:LINK|CODE|FAILURE)\b|[\W_]", "", words), other]


def drawn(logs):
    """The row groups of the sample: (path, number of the group in its file). The seed stands in the result file."""
    names = {}
    for path in glob.glob(f"{logs.base}/agent_session_logs/*.parquet"):
        part, group = re.search(r"part_(\d+)_of_\d+\.rg(\d+)\.", path).groups()
        names[5 * int(part) + int(group)] = (path, int(group))
    opened = {633, 909, 1252, 1715, 2086, 2139}  # Read by hand before, so they could only serve development.
    rest = [number for number in range(2522) if number not in opened]
    random.Random(logs.seed).shuffle(rest)
    numbers = rest[20:220]  # The first 20 served development as well.
    if hashlib.sha256(json.dumps(numbers, separators=(",", ":")).encode()).hexdigest() != logs.drawn:
        raise SystemExit("these are not the row groups that the result file names")
    return [names[number] for number in numbers]


def read_row_group(logs, path, number, tools):
    """Every conversation of one row group but the first, which may have begun in the row group before."""
    first = 30_000 * number
    here = (f"(select session.id s, data.source src, data.role ro, data.content c, file_row_number f "
            f"from read_parquet('{path}', file_row_number=true) "
            f"where file_row_number between {first} and {first + 29_999})")
    place = dict(logs.db.execute(f"select s, min(f) from {here} group by 1").fetchall())
    rows = collections.defaultdict(list)
    for session, source, texts in logs.db.execute(
            f"select s, src, list_transform(c, lambda x: x.text) from {here} where ro = 'user' order by f").fetchall():
        rows[session].append((source, "\n".join(text or "" for text in texts or [])))
    order = list(dict.fromkeys(logs.task_of[session] for session in sorted(place, key=place.get)))
    found = []
    for task in order[1:]:
        data = logs.tasks[task]
        owner = data["repository"].split("/")[0]
        turns, seen, typed = [], set(), set()
        for _, session, event, _, _ in data["sessions"]:
            own = rows.get(session, [])
            prompt = tools[0](next((text for source, text in own if source is None), ""))  # The platform's own text.
            if logs.human(event):
                texts, known, closed = request_texts(event, prompt, logs.prompts.get(session), seen)
                turns.append(["request", known, closed, *describe(texts, owner, tools)])
            for source, text in own:  # What a person typed while the agent worked, even if a program had started it.
                if source and source.startswith("command") and (source, text) not in typed:
                    typed.add((source, text))
                    inner = _STEER.search(text)
                    words = html.unescape(inner.group(1) if inner else text).strip()
                    turns.append(["typed while it works", True, True, *describe([words], owner, tools)])
        found.append({"task": task, "last": task == order[-1], "turns": turns})
    return found


def prepare_sample(logs):
    logs.metadata()
    logs.task_of = {session[1]: task for task, data in logs.tasks.items() for session in data["sessions"]}
    logs.prompts = dict(logs.rows("select id, prompt from {} where prompt is not null", "agent_sessions"))


def read_sample(logs):
    groups, state, found = drawn(logs), {}, {}

    def piece(part):
        if not state:
            prepare_sample(logs)
            state["tools"] = words_of_definition()
        return {os.path.basename(path): read_row_group(logs, path, number, state["tools"]) for path, number in part}

    for begin in range(0, len(groups), 10):
        found.update(cached(f"words_{begin:03d}", functools.partial(piece, groups[begin:begin + 10])))
    return found


def join_row_groups(members):
    """Row groups that share a repository are one cluster. `members` maps a row group to its repositories."""
    parent = {}

    def root(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for group, repositories in members.items():
        for repository in repositories:
            parent[root("r" + repository)] = root("g" + group)
        root("g" + group)
    return {group: root("g" + group) for group in members}


WORDS_AT, ENGLISH_AT, MARKS_AT, STORED_AT = 3, 4, 5, 6


def forget_stored(talks, conversations=5):
    """Long messages that one owner sent in the same form to five or more conversations are saved prompts. Only the code
    and the result files say: 200 characters, the same first 80, five conversations."""
    used = collections.defaultdict(set)
    for key, turns in talks.items():
        for turn in turns:
            if turn[STORED_AT]:
                used[turn[STORED_AT]].add(key)
    saved = {key for key, where in used.items() if len(where) >= conversations}
    return {key: [[*turn[:3], False, False, 0, None, False, False] if turn[STORED_AT] in saved else turn
                  for turn in turns] for key, turns in talks.items()}


def bit(label):
    return 1 << BITS.index(label)


CORRECTION, RULE, EXCEPTION, REVISION, WORK = (bit(label) for label in BITS)


def progress(marks):
    """How many parts of the pattern occur in their order: a correction, a rule in the same or a later message, new work
    in a later one, and an exception or a revision in a still later one."""
    best = 0
    for a, first in enumerate(marks):
        if not first & CORRECTION:
            continue
        best = max(best, 1)
        for b in range(a, len(marks)):
            if not marks[b] & RULE:
                continue
            best = max(best, 2)
            for c in range(b + 1, len(marks)):
                if not marks[c] & WORK:
                    continue
                best = max(best, 3)
                if any(mark & (EXCEPTION | REVISION) for mark in marks[c + 1:]):
                    return 4
    return best


def looser(marks):
    """The order of the first count: a correction anywhere; after the first rule, new work and an exception/revision."""
    rules = [place for place, mark in enumerate(marks) if mark & RULE]
    after = marks[rules[0] + 1:] if rules else []
    return (any(mark & CORRECTION for mark in marks) and any(mark & WORK for mark in after)
            and any(mark & (EXCEPTION | REVISION) for mark in after))


def word_gates(turns, known):
    """The seven gates on words, and the marks of the follow-ups. The first message of a conversation is not judged."""
    later = [turn for turn in turns[1:] if turn[WORDS_AT]]
    marks = [turn[MARKS_AT] for turn in later]
    english = 2 * sum(turn[ENGLISH_AT] for turn in later) > len(later)  # Only in the code: more than half of them.
    parts = progress(marks)
    return [known, bool(later), english, parts >= 1, parts >= 2, parts >= 3, parts >= 4], marks


def sample_funnel(logs):
    tasks, groups = logs.metadata(), read_sample(logs)
    repositories = {name: {tasks[row["task"]]["repository"] for row in rows} for name, rows in groups.items()}
    cluster = join_row_groups(repositories)
    talks = forget_stored({row["task"]: row["turns"] for rows in groups.values() for row in rows})
    table = []
    for name, rows in groups.items():
        for row in rows:
            turns = talks[row["task"]]
            gates, marks = word_gates(turns, all(turn[1] for turn in turns))
            table.append({"task": row["task"], "cluster": cluster[name], "metadata": logs.gates(tasks[row["task"]]),
                          "words": gates, "marks": marks, "last": row["last"]})
    return table


# ---------------------------------------------------------------- DataClaw

_STRING = re.compile(r'"(?:[^"\\]|\\.)*"', re.S)
_HOLE = r"\[[A-Z][A-Z_0-9]*[^\[\]\"]{0,40}\]"
_NUMBER_WITH_HOLE = re.compile(rf"(?:-?[\d.eE+]*{_HOLE})+[\d.eE+-]*")
_ESCAPE = re.compile(r"\\(u[0-9a-fA-F]{4}|[^u]|u[0-9a-fA-F]{0,3})", re.S)
# TEXT: not written by a person, but the list of the code did not have them: a timer of a loop, and a program's nudge.
_ALSO_AUTOMATIC = re.compile(r"\s*(?:<<autonomous-loop|Continue if you have next steps, or stop and ask for "
                             r"clarification)")
_EDIT_TOOLS = re.compile(r"(?i)^(?:edit|write|multiedit|notebookedit|apply_patch|replace|write_file|edit_file|"
                         r"edit_file_v2|create_file|str_replace_editor|search_replace|patch)$")
_HOST = r"(?:github|gitlab|gitee|bitbucket|codeberg)\.(?:com|org)[/:][\w.-]+/[\w.-]+"
_ADDRESS = rf"(?:https?://(?:[^@\s/]+@)?|git@|ssh://git@){_HOST}"
# The repository of the session: its remotes, its configuration, and a clone.
_REMOTE = re.compile(rf"(?:^|[\s\"'])(?:(?:origin|upstream|fork)\s+|url\s*=\s*){_ADDRESS}")
_CLONE = re.compile(rf"git clone[^\n]*?{_HOST}"
                    r"|\bgh (?:pr|issue|repo|run|api|release)\b[^\n]*?(?:-R |--repo[ =]|repos/)[\w.-]+/[\w.-]+")
# TEXT: git names it as well when it fetches, pulls or pushes ("From https://github.com/a/b"). The code did not look.
_TRAFFIC = re.compile(rf"^\s*(?:From|To) (?:https?://(?:[^@\s/]+@)?|git@|ssh://git@)?{_HOST}\s*$", re.M)
_COMMIT = re.compile(r"(?:\bcommit |HEAD is now at |HEAD detached at |\[[\w./#-]+(?: \(root-commit\))? )"
                     r"[0-9a-f]{7,40}\b"
                     r"|^(?:\* )?(?:[0-9a-f]{7,12}|[0-9a-f]{40}) (?=\S)", re.M)


def short(value):
    return hashlib.sha256(json.dumps(value).encode()).hexdigest()[:16]


def repaired(line):
    """One upload has placeholders in place of numbers and inside of escapes, which is no valid JSON."""
    fixed = _ESCAPE.sub(lambda m: m.group(0) if m.group(1)[0] != "u" or len(m.group(1)) == 5 else " ", line)
    out, place = [], 0
    for found in _STRING.finditer(fixed):
        out += [_NUMBER_WITH_HOLE.sub("0", fixed[place:found.start()]), found.group(0)]
        place = found.end()
    return "".join([*out, _NUMBER_WITH_HOLE.sub("0", fixed[place:])])


def strings(value):
    """Every string inside of a tool's input or output."""
    if isinstance(value, str):
        return value
    inside = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
    return "\n".join(map(strings, inside))


def moment(text):
    """Seconds since 1970, or None if the time is masked."""
    try:
        return datetime.datetime.fromisoformat(text).timestamp()
    except ValueError:
        return None


def typed_messages(messages, lists):
    """(time, text) of what the person typed. The text is empty for a stored command without words of the person."""
    command = None
    for message in messages:
        if message.get("role") != "user":
            continue
        when, text = str(message.get("timestamp")), lists._INLINE.sub("", message.get("content") or "").strip()
        before, command = command, None
        if before is not None:  # The text that a stored command stands for follows at once.
            a, b = moment(before), moment(when)
            if when == before or (a is not None and b is not None and 0 <= b - a < 0.1):
                continue
        if text.startswith("<command-message>"):
            command = when
            words = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
            yield when, words.group(1).strip() if words else "", False
        elif text and not lists.INJECTED.match(text):
            text = lists._STEERING.sub(r"\1", text.rpartition("## My request for Codex:")[2])
            own = lists._ATTACHED.sub("", text).replace(lists._MARK, ".").strip().removeprefix("\u276f").strip()
            yield when, own, bool(_ALSO_AUTOMATIC.match(text))


def read_session(line, upload, person, tools):
    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        data = json.loads(repaired(line.decode()))
    lists, benchmark = tools[5], tools[4]
    edits = repository = traffic = commit = False
    messages = data.get("messages") or []
    for message in messages:
        for use in message.get("tool_uses") or []:
            asked, shown = (strings(use.get(side)).replace(lists._MARK, ".") for side in ("input", "output"))
            shell = use.get("tool") in lists.SHELL_TOOLS
            edits = edits or bool(_EDIT_TOOLS.match(str(use.get("tool")))) or "*** Begin Patch" in asked
            repository = repository or bool(_REMOTE.search(asked) or _REMOTE.search(shown) or _CLONE.search(asked))
            traffic = traffic or (shell and bool(_TRAFFIC.search(shown)))
            commit = commit or (shell and "git" in asked and bool(_COMMIT.search(shown)))
    typed, said, flags = list(typed_messages(messages, lists)), [], {}
    for when, text, automatic in typed:
        key = short(text)
        said.append([when, key, automatic])
        if key not in flags:
            flags[key] = ["request", True, True, *describe([text], person, tools)]
    times = [(moment(when), len(text)) for when, text, _ in typed]
    agents = (str(data["session_id"]).endswith(":subagents")
              or (len(times) > 1 and all(size >= 200 for _, size in times)
                  and any(a and b and b - a < 1 for (a, _), (b, _) in itertools.pairwise(times)))
              or any(benchmark.search(text) for _, text, _ in typed[:1]))
    place = hashlib.sha256(f"{upload}|{data.get('project')}".encode()).hexdigest()
    return {"id": short(data["session_id"]), "person": short(person), "project": short([person, data.get("project")]),
            "served_development": int(place[:8], 16) % 4 == 0,  # Only in the code: one project in four, by this number.
            "start": str(data.get("start_time")), "agents": agents, "edits": edits, "repository": repository,
            "traffic": traffic, "commit": commit, "said": said}, flags


def read_upload(path, upload, tools):
    """What one file shows, as flags: its sessions, and every message that a person typed."""
    if not tools:
        tools.extend(words_of_definition())
    rows, flags = [], {}
    with open(path, "rb") as handle:
        for line in handle:
            if line.strip():
                row, own = read_session(line, upload, upload.partition("__")[0], tools)
                rows.append(row)
                flags.update(own)
    return {"rows": rows, "flags": flags}


def read_dataclaw(raw):
    tools, rows, flags = [], [], {}
    for path in sorted(glob.glob(os.path.join(raw, "*", "*", "*.jsonl"))):
        upload = path.split(os.sep)[-3]
        name = f"uploads_{short(os.path.relpath(path, raw))}"
        got = cached(name, functools.partial(read_upload, path, upload, tools))
        rows += got["rows"]
        flags.update({(short(upload.partition("__")[0]), key): value for key, value in got["flags"].items()})
    return rows, flags


def dataclaw_sessions(raw):
    """Parts of one session are joined, and of its branches only the longest counts. The text does not say either."""
    rows, flags = read_dataclaw(raw)
    parts = collections.defaultdict(list)
    for row in rows:
        parts[row["id"]].append(row)
    whole_sessions = []
    for same in parts.values():
        same.sort(key=lambda row: row["start"])
        home = ([row for row in same if row["served_development"]] or same)[0]
        said = dict.fromkeys((when, key) for row in same for when, key, automatic in row["said"] if not automatic)
        seen = {flag: any(row[flag] for row in same) for flag in ("agents", "edits", "repository", "traffic", "commit")}
        whole_sessions.append({"id": home["id"], "person": home["person"], "project": home["project"],
                               "development": home["served_development"], "said": [key for _, key in said], **seen})
    kept = {}
    for row in sorted(whole_sessions, key=lambda row: (-len(row["said"]), row["id"])):
        start = row["said"][:2]
        kept.setdefault((row["project"], *start) if len(start) == 2 else row["id"], row)
    return list(kept.values()), flags, len(rows), len(whole_sessions)


def dataclaw_funnel(raw):
    sessions, flags, _, _ = dataclaw_sessions(raw)
    talks = forget_stored({row["id"]: [flags[row["person"], key] for key in row["said"]] for row in sessions})
    table = []
    for row in sessions:
        gates, marks = word_gates(talks[row["id"]], True)
        table.append({"id": row["id"], "cluster": row["person"], "development": row["development"], "marks": marks,
                      "person": not row["agents"], "first": [not row["agents"], len(row["said"]) >= 2, row["edits"]],
                      "state": [row["repository"] or row["traffic"], row["commit"]], "words": gates[1:]})
    return table


# ---------------------------------------------------------------- the claims

def by_cluster(rows, count):
    """(hits, size) for every cluster."""
    groups = collections.defaultdict(lambda: [0, 0])
    for row in rows:
        hits, size = count(row)
        groups[row["cluster"]][0] += hits
        groups[row["cluster"]][1] += size
    return [tuple(pair) for pair in groups.values()]


def funnel_claims(logs, out):
    meta = cached("metadata", lambda: metadata_funnel(logs))
    out["funnel.total"] = whole(meta["total"])
    out["funnel.metadata"] = whole(meta["passed"])
    out["funnel.metadata_share"] = percent(meta["passed"] / meta["total"])
    out["t.funnel.2.3"] = whole(meta["total"])  # Row 1 is the heading "All conversations, by metadata".
    line = 3
    for name in METADATA:
        gate = meta["gates"][name]
        for column, key in enumerate(["rejected", "left", "fails", "alone"], 2):
            out[f"t.funnel.{line}.{column}"] = whole(gate[key])
        line += 1
    rows = sample_funnel(logs)
    text = funnel((row["metadata"] + row["words"] for row in rows), METADATA + WORDS)
    out[f"t.funnel.{line + 1}.3"] = whole(text["gates"][METADATA[-1]]["left"])  # The row after the sample's heading.
    line += 2
    for name in WORDS:
        gate = text["gates"][name]
        for column, key in enumerate(["rejected", "left", "fails", "alone"], 2):
            out[f"t.funnel.{line}.{column}"] = whole(gate[key])
        line += 1
    good = [row for row in rows if all(row["metadata"])]
    out["funnel.sample"] = whole(len(rows))
    out["funnel.sample_metadata"] = whole(len(good))
    out["funnel.sample_all"] = whole(text["passed"])
    every = clustered(by_cluster(good, lambda row: (all(row["words"]), 1)))
    ends = (("", "share"), ("_low", "low"), ("_high", "high"))
    for end, key in ends:
        out[f"funnel.estimate{end}"] = whole(round(every[key] * meta["passed"]))
    work = clustered(by_cluster(good, lambda row: (all(row["words"][:6]), 1)))
    for end, key in ends:
        out[f"scale.candidates{end}"] = whole(round(work[key] * meta["passed"]))
    loose = sum(all(row["words"][:3]) and looser(row["marks"]) for row in good)
    out["funnel.looser"] = whole(loose)
    out["funnel.looser_estimate"] = whole(round(loose / len(good) * meta["passed"]))
    talks = [row for row in rows if all(row["words"][:3])]
    out["funnel.talks"] = whole(len(talks))
    out["funnel.messages"] = whole(sum(len(row["marks"]) for row in talks))
    out["funnel.pattern"] = f"{whole(sum(row['words'][6] for row in talks))} of {whole(len(talks))}"
    return talks


def dataclaw_claims(raw, out):
    rows = dataclaw_funnel(raw)
    out["dataclaw.sessions"] = whole(len(rows))
    out["dataclaw.all_parts"] = whole(sum(all(row["first"] + row["words"]) for row in rows))
    out["dataclaw.all_gates"] = whole(sum(all(row["first"] + row["state"] + row["words"]) for row in rows))
    # The shares of what people do: only persons' sessions outside of the projects on which the patterns were written.
    talks = [row for row in rows if row["person"] and not row["development"] and all(row["words"][:2])]
    out["dataclaw.talks"] = whole(len(talks))
    out["dataclaw.messages"] = whole(sum(len(row["marks"]) for row in talks))
    out["dataclaw.pattern"] = f"{whole(sum(row['words'][5] for row in talks))} of {whole(len(talks))}"
    each = collections.Counter()
    for row in talks:
        each[row["cluster"]] += len(row["marks"])
    out["dataclaw.people"] = whole(len(each))
    out["dataclaw.largest"] = percent(max(each.values()) / sum(each.values()))
    return talks


def audit_claims(found, out, talks):
    out["audit.items"] = whole(found["items"])
    sizes = {(row["marked"], row["unmarked"]) for row in found["messages"].values()}
    if len(sizes) != 1:
        raise SystemExit("the rows of the audit differ in size")
    out["audit.marked"], out["audit.unmarked"] = (whole(n) for n in sizes.pop())
    out["audit.kappa_correction"] = f"{found['kappa']['correction']:.2f}"
    out["audit.kappa_exception"] = f"{found['kappa']['scoped_exception']:.2f}"
    both = ("agentlogs", "dataclaw")
    out["audit.rules"] = whole(sum(found["reuse"][corpus]["all"][1] for corpus in both))
    for corpus in both:
        out[f"audit.reuse_{corpus}"] = "{} of {}".format(*found["reuse"][corpus]["confirmed"])
    line = 0
    for corpus in ("agentlogs", "dataclaw"):
        for label in LABELS:
            line += 1
            row = found["messages"][f"{corpus}.{label}"]
            if talks.get(corpus):
                own = talks[corpus]
                flag = bit(label)
                out[f"t.prevalence.{line}.2"] = percent(sum(any(m & flag for m in t["marks"]) for t in own) / len(own))
                out[f"t.prevalence.{line}.3"] = percent(sum(bool(m & flag) for t in own for m in t["marks"])
                                                       / sum(len(t["marks"]) for t in own))
            out[f"t.prevalence.{line}.4"] = f"{row['right']} of {row['marked']}"
            out[f"t.prevalence.{line}.5"] = f"{row['missed']} of {row['unmarked']}"
            share, low, high = mover([(row["stand_for_marked"], row["right"], row["marked"]),
                                      (row["stand_for_unmarked"], row["missed"], row["unmarked"])])
            out[f"t.prevalence.{line}.6"] = f"{percent(share)} [{bare(low)}, {bare(high)}]"


def numbers(root, work=None):
    """name of a number in the paper -> the number as it is printed there. Without `work`, only those of the audit."""
    out, talks = {}, {}
    if work:
        Folders.data, Folders.pieces = os.path.join(work, "data"), os.path.join(work, "recount")
        Folders.source = os.path.join(root, "src")
        with open(os.path.join(root, "results/traces/agentlogs.json"), encoding="utf-8") as handle:
            plan = json.load(handle)  # Only for the revision, the lists of events and licences. No count comes from it.
        talks["agentlogs"] = funnel_claims(AgentLogs(Folders.data, plan), out)
        talks["dataclaw"] = dataclaw_claims(Folders.data, out)
    audit_claims(audit(root), out, talks)
    return out
