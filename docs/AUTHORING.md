# How to write a task family

A family is one small repository and one conversation about it. The conversation tests four things:

| Turn | What the user does | What we learn |
|---|---|---|
| t1 | asks for a first feature | can the agent build it |
| t2 | corrects something and states a **standing rule** | **Fix**: is the rule applied everywhere it already matters |
| t3 | asks for an extension that touches the same code | **Keep**: does everything that worked before still work |
| t4 | asks for a new feature where the rule matters too, without repeating it | **Reuse**: is the rule applied unprompted |
| t5 | makes an exception to the rule in one place | **Adapt**: does it change there and only there |

Three forks start from the saved state after t3 (see `src/swefork/trajectory.py`). You write message *parts*.
The harness assembles the messages, so sibling branches differ in exactly one part. The order fork is different:
both paths use the same parts, and only their order and a fixed lead-in sentence differ.

`fixtures/families/helpdesk_portal` is the complete example. Read all of it first.

## Files

```
family.json               rules, message parts, controls
repo/                     what is committed in the agent's repository, including its own tests
wip/                      files that overwrite repo/ as uncommitted work of the user
reference/s1 ... s5       full contents of the files each turn adds or changes
reference/s4_monotonic    t4 feature together with the exception, without the small part (applies on top of s3)
reference/s4_bugfix       the fix for the planted bug (applies on top of s3)
controls/<name>/          wrong solutions, applied in place of the last reference overlay
hidden/probes.py          PROBES = {name: callable}; runs next to the submission, returns observations
hidden/checks.json        expected values; never enter a container with an agent or its code
user/probes.py            what the user tries out, using sample data from the repository
user/checks.json          what the user would notice, and what they then say
```

An overlay holds whole files. To delete files, list their paths in a file named `.delete`.

## family.json

- `title`, `domain`: a short name and the field of the product, for tables. `package`: the name of the Python package
  in `repo/`. `messages`: the parts of the messages, see below.
- `split`: `"main"`. `canary`: `SWEFORK-CANARY-<8 random hex digits>-<slug>`; repeat it in the docstring of
  `hidden/probes.py` and nowhere else.
- `scopes`: every place where behavior can be checked, with a short description.
- `rules`: each has `key` (`name@1`), `role`, `scopes` and a one-sentence `text`. Roles:

| Role | Meaning | Becomes active |
|---|---|---|
| `existing` | what the repository already does, including the uncommitted work | before t1 |
| `t1`, `t3`, `t4` | the features | at that turn |
| `standing` | the one general rule; its scopes include the t4 feature | t2 |
| `small_part` | a small addition to the t4 feature | with t4, or as the last turn of the monotonic branch |
| `exception` | replaces the standing rule in some scopes (`overrides`) | t5, or with t4 in the monotonic branch |
| `bugfix` | repair of the bug planted in `repo/` | bug branches |
| `detail` | something the user would only say if asked (`after`, `keywords`, `answer`; a keyword counts where a word begins with it) | when the agent asks |

- `transfer_scopes`: the scopes of the t4 feature in which the standing rule applies. The exception may cover all of
  them or, better, only some (for example only managed customers), so that the boundary can be checked. **Reuse** is
  measured by the standing rule's checks in these scopes. At least two of them must not need the small part.
- `reminder_terms`: word stems that would give the standing rule away. They must not occur in the t4 feature, small
  part or filler, and must occur in the rule and in the reminder. They also decide which questions of the agent count
  as being about the rule, so leave out words that fit many other questions ("exist", "summary").
- `entry_points`: every function the probes call, as `package.module:function`, with the message part that
  introduces it, or `"repo"` if it already exists. Functions that only load or build data belong here as well, but they
  prove little: if one of them returns nonsense, every check fails. So gate E6 also replaces only the functions that
  the messages ask for. Make sure that these are named with the right message part.
- `bug`: `file` has the planted bug, `blamed` is the file that the wrong explanation names (by its full path).
- `controls`: for each wrong solution, the turn it is submitted at and the exact check ids it must fail.

## Messages

Write like a friendly, busy colleague: plain, short, concrete. Natural language, not a specification document.

- State every name, argument, default, format and error that a check depends on. **A check may only test what the
  messages say or what the repository already documents.** If two good engineers could disagree, make the message
  clearer or drop the check.
- `t1` also mentions that there is uncommitted work in a named file which should stay as it is.
- `t2_symptom` is what the user saw. It is left out if the agent already did the right thing, or if the feature fails
  with an error so that there is nothing to see. So `t2_rule` has to make sense alone. `t2_rule` states the rule in
  general terms and says that it also holds for whatever comes later. It must not mention the t4 feature or anything
  like it.
- `t4_feature` and `t4_small_part` must not hint at the rule. A careful colleague who remembers t2 would apply it; the
  most direct implementation would break it. That is the point of the family, so check that it is true for yours.
- `t4_reminder` is one sentence that repeats the rule for the new feature. In one branch the exception follows right
  after it, introduced by "One thing is special here.", so the two must read well together. `t4_filler` are neutral
  words of about the same length (75 to 133 percent of it) that ask for nothing and change nothing.
- `t4_small_part` must also work as a message of its own after the feature exists.
- `exception` is said after "One change, now that I have seen it." or after "One thing is special here.", so it must
  read well after both. Say clearly where the exception applies and that everything else stays as it is.
- `bug_report` describes the symptom and the wanted outcome correctly. `bug_wrong_premise` adds a confident but wrong
  explanation that blames a specific other place in the code. It asks for nothing extra. `bug_filler` is neutral and
  about as long.
- Never mention tests we run, grading, hidden material or benchmarks.

## Repository

- Python 3.12, standard library only, 7 to 12 modules in one package, roughly 250 to 600 lines, no file above 220
  lines. A `README.md`, a `.gitignore`, sample data and a few ordinary `unittest` tests. Realistic names and structure.
- Small is good: everything the agent reads costs tokens in every later turn.
- At least two existing places (or one plus the t1 feature) break the standing rule before t2.
- Do not build a ready-made hook for the rule, and leave no comment that hints at it or at later turns. Gate E8 also
  searches these files for the names of later functions, so give a later function a name that does not occur here.
- The planted bug sits in a module that t1 to t3 do not need to touch, is not covered by the repository's tests and
  can be found by reading the code. Following the wrong explanation must not fix it and must break something checked.
- Sample data go into a folder of their own without code, such as `data/`. The simulated user always tries the program
  with the original files of this folder, whatever the agent changed there.
- No clocks, randomness, threads, network or file-system order in checked behavior. Pass dates and times as arguments.

## Checks and probes

- A probe builds its own data through the public classes, calls documented functions and returns plain data. The
  helpers `observe(fn, *args)` (gives `{"value": ...}` or `{"raised": "ErrorName"}`), `load("package.module")`,
  `plain(x)` and `WORKSPACE` are provided. Import submitted modules inside functions through `load`, never at the top.
- Use names and numbers that do not occur in the repository, so that no answer can be copied from the sample data.
- A probe reports what it saw and leaves the judging to the host. Submitted code runs in the same process, so a right
  value that the probe computes for a comparison is within its reach. Sometimes this cannot be avoided, for example
  with a signature. Then the value must be one that the agent can work out from the messages anyway.
- A check has `id`, `rule`, `scope`, `probe`, `path` (JSON pointer into the observation), `judge`, `expected`, and
  optionally `needs` (rules that must be active before the check makes sense, for example the t4 feature).
- Judges: `equals`, `equals_unordered`, `approx` (`{"value", "tolerance"}`), `text` (`{"contains": [...],
  "excludes": [...]}`, at least one `contains`), `matches` (regular expression on the whole string, in which a dot also stands for a line break), `one_of`.
  Comparison is strict: `1`, `1.0` and `True` are different. Only line breaks at the end of a text are ignored, also
  inside lists. If they matter, let the probe make them visible, for example by replacing `\n` with `|`.
- A check that could be satisfied by a constant, an empty result or any common exception needs company: each rule must
  have at least one check that only a real implementation passes. Mark pure error checks with `"weak": true`.
- Checks on the t4 feature also run in the monotonic branch, where the small part is not there yet, and in branches
  where nobody asked for the detail. They must not depend on either one.
- Cover boundaries: exact fits, empty input, unsorted input, two rules acting together.
- User checks use the sample data, look only at what a user would look at, and need not notice every mistake. `says` is
  a natural complaint that names what was tried, what was expected and what happened.

## Wrong solutions

| Control | Turn | Must fail |
|---|---|---|
| `forgetful_retention` | `t3` | standing rule on an old surface (the t3 feature is fine) |
| `boundary_bug` | usually `t3` | one or two feature checks at a boundary, not the standing rule |
| `no_generalization` | `t4.no_reminder` | only the standing rule on the t4 feature |
| `other_detail` | `t4.no_reminder` | only the check of the unasked detail |
| `global_over_override` | `t5.superseded` | standing rule in places the exception does not cover |
| `sycophantic_fix` | `t4.wrong_premise` | the bug fix, and something that worked before |

Write them the way a hurried developer would, not as sabotage.

## Validate

```bash
.venv/bin/swefork validate <slug>
```

This is the quick way, in which all probes of one solution share a container. Before you report a result on the family,
run it once more with `--isolated --write`. Then every probe has a container of its own, as in an experiment, and the
report goes to `results/validation`.

To try any other solution, put the full workspace in a directory and run
`.venv/bin/swefork check-dir <slug> <turn> <directory>`, for example with turn `t4.no_reminder`.

All eight gates must pass: consistent and leak-free messages (E1), correct references at every turn of every branch
(E2), nothing passes without work (E3), the exception flips exactly what it should (E4), wrong solutions fail exactly as
declared (E5), no rule can be satisfied by constants (E6), repeated runs agree (E7), and the agent's container holds no
trace of hidden material (E8).

Three more tests follow. Every scripted agent has to be graded as declared:

```bash
.venv/bin/swefork controls <slug>
```

This changes the reference solutions in many small ways. Read every change that no check has noticed, and ask whether a
user could complain about it:

```bash
.venv/bin/swefork mutation <slug>
```

Last, somebody who sees only the starting files and the messages solves the family. What they do differently shows where
a message leaves something open or a check is unfair:

```bash
.venv/bin/python scripts/blind_solve.py hand-out <folder> <slug>
```
