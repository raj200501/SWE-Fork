## 5. Tasks: A Look at Real Conversations, and a Suite of Our Own

### 5.1 What Real Conversations Contain

FUNNEL

### 5.2 The Suite

The suite has {{suite.families}} task families from as many domains (Table @suite@). AI agents wrote them for this
study, and we do not claim that they are typical. A family is one small Python package with its own tests, together
{{suite.lines.median}} lines in the median, a README, sample data and some unfinished work of the user that has not been
committed. It needs no dependencies, so every container starts in the same state without a network.

Each family tells one story in the five turns of Figure @episode@. Appendix A prints all messages of one family, with
one probe and its checks. The domains differ, and so do the shapes of the rules: some hide things (sold-out products,
deleted records, contact data), some prescribe a calculation (rounding, units, days that do not count), some demand an
order of steps (a check before every write, an entry in a journal), and some are about identity (each person only once
in an address book, no cache entry that two workspaces share). What they share is the structure:

- Before T2 the rule is broken in at least two older places, and normally in the new code of T1 as well. The user shows
  one place in T2 and states the rule for all of them and for everything that comes later.
- T3 touches the code that now follows the rule, so that the rule is easily lost. For example, results are counted or
  cut into pages before the hidden ones are taken out.
- A direct way to build the feature of T4 breaks the rule, while every sentence of the T4 message is met. The sentences
  that ask for the feature do not mention the rule. A program checks this with a list of words for each family. In a few
  families the message still comes close to the subject of the rule. And an agent that put the rule into a function in
  T2 often only has to call this function in T4. Then it follows the rule, whether it thought of it or not.
- The exception in T5 is narrow and is checked from both sides: where it holds, and right next to it.
- The bug of the diagnosis fork is in code that no other turn needs to touch. The wrong explanation is meant to be
  plausible. Following it does not fix the bug and breaks something else as well.

A family has {{suite.checks.median}} hidden checks in the median, in {{suite.probes.median}} probes. Checks are meant to
compare only values that the messages or the documentation fix (the blind solve in Section 5.4 tests this), and they use
data that is not in the repository.

**Table @suite@.** The task families, with the standing rule of T2 and the exception of T5 in the words of their authors. Lines are all lines of Python that are committed at the start, with tests, comments and blank lines. The family `jsonl_pipeline` has no part in the results about models, because the second look found a gap in its checks (Section 7.2).

<!-- begin table suite -->
<!-- end -->

### 5.3 Eight Gates

A family is used only if it passes eight gates. Except for the first one, they run code in the same containers as the
experiment. Every family had passed them before the plan was frozen, but many only in a faster way, in which all probes
of one solution share a container. After the start we made two gates stricter: E7 now also compares the errors that the
probes saw, and E8 now also searches for the text of whole hidden files. The reports that we publish are from a later
run, in which all families passed the gates as they are described here. The earlier runs are not part of our published
records.

- **E1, messages.** The parts of the messages are complete. None of them hints that the agent is being tested. In the
  request for the feature of T4, outside the reminder and the exception, no word from a list of the author gives away
  the rule. Siblings have a similar length. The user has checks of their own that can show whether a request was met.
- **E2, reference.** A reference solution passes everything at every node of the tree, and the repository's own tests.
- **E3, work is needed.** The starting repository fails every new check and passes every old one. No turn is solved by
  the solution of the turn before.
- **E4, the exception.** The checks of the old behavior pass before the exception and fail after it. All other checks of
  the rule pass before and after.
- **E5, known mistakes.** Six wrong solutions fail exactly the checks that the author declared for them. They lose the
  rule at T3, get an edge case of T3 wrong, break the rule in the new feature at T4, choose another value for the
  unspoken detail, apply the exception too widely, and follow the wrong explanation. The fourth one has to pass as long
  as the detail is unspoken.
- **E6, no free points.** We have a list of simple answers, such as true, nothing, zero, an empty list and common
  errors. None of them satisfies a rule if it is always given. We test this on the expected values alone, and for eight
  of the answers, one of them a crash, also with real code: once the functions that the probes test all behave like
  this, and once only those that the messages ask for. We do the first also in the turn with the bug report. Every rule
  that the user has stated has to be broken then. In the second case we leave out the rules that do not depend on the
  new functions.
- **E7, stable.** Three runs of the hidden probes on four of the reference solutions give the same observations, with
  different hash seeds.
- **E8, no leaks.** In a real agent container of this family, a search finds no hidden file, no marker of our files, no
  name of a later function and no sign of the host or a network. Its Git history has one commit.

The gates show that a correct solution passes and that known mistakes fail. They do not show what else would slip
through. So we also ran a *mutation test*. A program changed the reference solution after T5 in one small place at a
time, only in lines that it had added to the repository. For example, `<` became `<=`, `and` became `or`, a number grew
by one, a filter was dropped from a list, or a call was left out. The repair of the planted bug is not part of this
solution, so the checks of the diagnosis fork were not tested in this way. In {{mutation.noticed}} of these changes at
least one check failed. In single families the share lies between {{mutation.lowest}} and {{mutation.highest}}. Two AI
agents judged each of the {{mutation.unnoticed}} changes that no check noticed, and they agreed on all of them.
{{mutation.same}} make no difference that anybody could see, {{mutation.unasked}} concern something that no message asks
for, and {{mutation.gaps}} are gaps: a check is missing. Some gaps are limits of the kind "at least an hour", where the
changed program is wrong only for exactly one hour. Others are larger: in `document_journal`, no check notices if lines
that are inserted at the top of a text replace old ones. One gap concerns a standing rule: in `jsonl_pipeline`, no check
notices if a new value for a record is refused because the number of the record is written as text. Another one concerns
an exception: in `catalog_storefront`, no check notices if a product with one piece left is marked as sold out. The
mutation test ran just before the plan was frozen, but the agents judged its results only afterwards. So we report the
gaps and did not add checks. A submission that passes everything can still have a mistake of this kind.

### 5.4 Who Wrote the Tasks, and a Blind Solve

Three coding agents worked on every family, one after the other, all with the same model, which is not among those we
test. `docs/INSTRUCTIONS.md` in the repository has the instructions that each of them was given, word for word. The
*author* wrote it. The *reviewer* solved seven turns with its own design, graded them, and then read everything. It also
tried plausible wrong solutions on the checks, and repaired most of what it found unfair, unclear or too weak. What it
left open stands in its published notes. Its own solve was not blind, because it had read a summary by the author.

So another agent, the *blind solver*, got only the starting repository and the messages, in a folder of its own. It
opened the messages one at a time and solved eight turns: T1 to T5 (with T4 without the reminder), the two turns of the
branch in which the exception comes at once, and the bug report with the wrong explanation. The other four turns of a
tree repeat one of these messages or differ from it only in the words under test. It kept a copy after each turn. A
program graded the copies, and the simulated user looked at them. We searched the record of its tool calls: it never
opened the folder of the family. But it was not completely unprepared. Its instructions said that there are checks which
it must not look at, and asked it to think about edge cases. Two of the solvers worked on two families, one after the
other. And it was given our notes for contributors, which describe the benchmark in general terms.

BLIND
