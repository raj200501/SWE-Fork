## 5. Tasks: A Look at Real Conversations, and a Suite of Our Own

### 5.1 What Real Conversations Contain

FUNNEL

### 5.2 The Suite

The suite has {{suite.families}} task families from as many domains (Table @suite@). AI agents wrote them for this
study. We did not derive them from any log, and we do not claim that they are typical. A family is one small Python
package with its own tests, together {{suite.lines.median}} lines in the median, a README, sample data and some
unfinished work of the user that has not been committed. It needs no dependencies, so every container starts in the same
state without a network.

Each family tells one story in the five turns of Figure @episode@. The domains differ, and so do the shapes of the
rules: some hide things (sold-out products, deleted records, contact data), some prescribe a calculation (rounding,
units, days that do not count), some demand an order of steps (a check before every write, an entry in a journal), and
some are about identity (each person only once in an address book, no cache entry that two workspaces share). What they
share is the structure:

- After T1 the rule is broken in the new code and in at least two older places. The user shows one of them in T2 and
  states the rule for all of them and for everything that comes later.
- T3 touches the code that now follows the rule, so that the rule is easily lost. For example, results are counted or
  cut into pages before the hidden ones are taken out.
- The most direct way to build the feature of T4 breaks the rule, while every sentence of the T4 message is met. The
  message does not mention the rule or anything close to it. A program checks this with a list of words.
- The exception in T5 is narrow and is checked from both sides: where it holds, and right next to it.
- The bug of the diagnosis fork is in code that no other turn needs to touch. The wrong explanation is plausible, and
  following it does not fix the bug, or breaks something else.

A family has {{suite.checks.median}} hidden checks in the median, in {{suite.probes.median}} probes. Checks compare
values that the messages or the documentation fix, and use data that is not in the repository.

**Table @suite@.** The task families, with the standing rule of T2 and the exception of T5 in the words of their authors. Lines are all lines of Python that are committed at the start, tests included.

<!-- begin table suite -->
<!-- end -->

### 5.3 Eight Gates

A family is used only if it passes eight gates. Except for the first one, they run code in the same containers as the
experiment.

- **E1, messages.** The parts of the messages are complete. None of them mentions a test, and at T4 no word from a list
  of the author gives away the rule. Siblings have a similar length. The user has checks of their own that can show
  whether a request was met.
- **E2, reference.** A reference solution passes everything at every node of the tree, and the repository's own tests.
- **E3, work is needed.** The starting repository fails every new check and passes every old one. No turn is solved by
  the solution of the turn before.
- **E4, the exception.** The checks of the old behavior pass before the exception and fail after it. All other checks of
  the rule pass before and after.
- **E5, known mistakes.** Six wrong solutions fail exactly the checks that the author declared for them. They lose the
  rule at T3, make an error at a boundary, break the rule in the new feature at T4, choose another value for the
  unspoken detail, apply the exception everywhere, and follow the wrong explanation. The fourth one has to pass as long
  as the detail is unspoken.
- **E6, no free points.** No rule can be satisfied by answers that are always the same or by one common error. We test
  this on the expected values alone, and also with real code: once every function that the probes call behaves like
  this, and once only the functions that the messages ask for. Every rule that the user has stated has to be broken
  then.
- **E7, stable.** Repeated runs give the same observations, with different hash seeds.
- **E8, no leaks.** A real agent container of this family has no trace of hidden files, later functions, the host or a
  network, and its Git history has one commit.

The gates show that the checks are fair and that known mistakes fail. They do not show what else would slip through. So
we also ran a *mutation test*. A program changed the reference solution in one small place at a time, only in lines that
it had added to the repository: `<` became `<=`, `and` became `or`, a number grew by one, a filter was dropped from a
list, a call was left out. In {{mutation.noticed}} of these changes at least one check failed. In single families the
share lies between {{mutation.lowest}} and {{mutation.highest}}. Two AI agents judged each of the {{mutation.unnoticed}}
changes that no check noticed, and they agreed on all of them. {{mutation.same}} make no difference that anybody could
see, {{mutation.unasked}} concern something that no message asks for, and {{mutation.gaps}} are gaps: a check is
missing. Many gaps are limits of the kind "at least an hour", where the changed program is wrong only for exactly one
hour. One gap concerns a standing rule: in one family (`jsonl_pipeline`), no check notices if a correction is refused
because the number that names its record is written as text. We found the gaps after the plan was frozen, so we report
them and did not add checks. A submission that passes everything can still have a mistake of this kind.

### 5.4 Who Wrote the Tasks, and a Blind Solve

Three coding agents worked on every family, one after the other. The *author* wrote it. The *reviewer* solved seven
turns with its own design, graded them, and then read everything. It also tried plausible wrong solutions on the checks,
and repaired whatever was unfair, unclear or too weak. Its own solve was not blind, because it had read a summary by the
author.

So another agent, the *blind solver*, got only the starting repository and the messages, in a folder of its own. It
opened the messages one at a time and solved eight turns: T1 to T5, the two turns in which the exception comes at once,
and the bug report with the wrong explanation. The other four turns of a tree repeat one of these messages or differ
from it in one sentence. It kept a copy after each turn. A program graded the copies, and the simulated user looked at
them. We searched the record of its tool calls: it never opened the folder of the family. But it was not completely
unprepared. Like every agent in this project it was given our notes for contributors, which describe the benchmark in
general terms.

BLIND
