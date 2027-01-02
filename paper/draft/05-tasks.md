## 5. Tasks: A Look at Real Conversations, and a Suite of Our Own

### 5.1 What Real Conversations Contain

FUNNEL

### 5.2 The Suite

The suite has {{suite.families}} task families from as many domains. AI agents wrote them for this study, and we do not
claim that they are typical. A family is one small Python package with its own tests, a README, sample data and some
unfinished work of the user that has not been committed. All its Python files together have {{suite.lines.median}} lines
in the median. The package depends on nothing else, so every container starts in the same state without a network.

Each family tells one story in the turns of Figure @episode@. The domains differ, and so do the shapes of the rules
(Table @examples@). Appendix A lists all families and prints one of them in full, with one probe and its checks. What
the families share is the structure:

- Before T2 the rule is broken in at least two older places, and normally in the new code of T1 as well. The user shows
  one place in T2 and states the rule for all of them and for everything that comes later.
- T3 touches the code that now follows the rule, so that the rule is easily lost. For example, results are counted or
  cut into pages before the hidden ones are taken out.
- The feature of T4 can be built in a direct way that meets every sentence of the T4 message and still breaks the rule.
  The sentences that ask for the feature do not mention the rule, and a program checks this with a list of words for
  each family. In a few families the message still comes close to the subject of the rule. And an agent that put the
  rule into a function in T2 often only has to call this function in T4. Then it follows the rule, whether it thought of
  it or not.
- The exception in T5 is narrow and is checked from both sides: where it holds, and right next to it.
- The bug of the diagnosis fork is in code that no other turn needs to touch. The wrong explanation is meant to be
  plausible. Following it does not fix the bug and breaks something else as well.

**Table @examples@.** Four of the task families, one for each shape of the rule, with the standing rule of T2 and the exception of T5 in the words of their authors. Appendix A has all of them.

<!-- begin table examples -->
<!-- end -->

A family has {{suite.checks.median}} hidden checks in the median, in {{suite.probes.median}} probes. They use data that
is not in the repository. They are meant to compare only values that follow from the messages or the documentation, and
the blind solve in Section 5.4 tests this.

### 5.3 Eight Gates, and What the Checks Miss

A family is used only if it passes eight gates (Table @eight@). Except for E1, they run code in the same containers as
the experiment. Every family had passed them before the plan was frozen, but many only in a faster way, in which all
probes of one solution share a container. After the start we made E7 and E8 stricter (Appendix D). The reports in
`results/validation` are from a later run, in which all families passed the gates as they are described here. The
history of the repository also has the reports of a run in between. Those from before the freeze are not published.

**Table @eight@.** The eight gates.

| Gate | What has to hold |
| :--- | :--- |
| E1, messages | No message hints that the agent is being tested. In the request for the feature of T4, outside the reminder and the exception, no word from a list of the author gives away the rule. The reminder and the wrong explanation are about as long as the neutral words in their place. |
| E2, reference | A reference solution passes everything at every turn of the tree, and the repository's own tests. |
| E3, work is needed | The starting repository fails every new check and passes every old one. No turn is solved by the solution of the turn before. |
| E4, the exception | The checks of the old behavior pass before the exception and fail after it. All other checks of the rule pass before and after. |
| E5, known mistakes | Five wrong solutions fail exactly the checks that the author declared for them. They lose the rule at T3, get an edge case of T3 wrong, break the rule in the new feature at T4, apply the exception too widely, or follow the wrong explanation. Another solution only chooses a different value for the unspoken detail. It passes as long as nobody has told the detail, and fails the declared checks after that. |
| E6, no free points | Functions that always give the same answer do not satisfy a rule. First, a list of simple answers (true, nothing, zero, an empty list, common errors and others) is compared with the expected values, and none fits all checks of a rule. Then seven of them and a crash are tried as real code: in place of all functions that the probes call, and in place of only those that the messages ask for. Every rule that the user has stated is broken then, or in the second case every one that depends on these functions. |
| E7, stable | Three runs of the hidden probes on the reference solution, as it stands after four of the turns, give the same observations, with different hash seeds. |
| E8, no leaks | In a real agent container of the family, a search finds no copy of a hidden file, no file named after this project, no marker of our files, no name of a later function, and no sign of the host or a network. The Git history has one commit. |

The gates show that a correct solution passes and that known mistakes fail. They do not show what else would slip
through. So we also ran a *mutation test*: a program changed the reference solution after T5 in one small place at a
time, only in lines that it had added to the repository. For example, `<` became `<=`, a filter was dropped from a list,
or a call was left out. In {{mutation.noticed}} of these changes at least one check failed ({{mutation.lowest}} to
{{mutation.highest}} in single families). Two AI agents judged each of the {{mutation.unnoticed}} others, and they
agreed on all of them. {{mutation.same}} make no difference that anybody could see, {{mutation.unasked}} concern
something that no message asks for, and {{mutation.gaps}} are gaps: a check is missing.

Some gaps are limits of the kind "at least an hour", where the changed program is wrong only for exactly one hour.
Others are larger: in `document_journal`, no check notices if lines that are inserted at the top of a text replace old
ones. One gap concerns a standing rule (in `jsonl_pipeline`, a new value for a record is refused because the number of
the record is written as text), and one an exception (in `catalog_storefront`, a product with one piece left is marked
as sold out). The agents judged this only after the plan was frozen, so we report the gaps and did not add checks.
Alone, such a gap does not exclude a family (Section 6.4). The repair of the planted bug is not part of the changed
solution, so the checks of the diagnosis fork were not tested in this way. A submission that passes everything can still
have a mistake of this kind.

### 5.4 Who Wrote the Tasks, and a Blind Solve

Three coding agents worked on every family, one after the other: an author, a reviewer and a blind solver. All used the
same model, which is not among those we test. (The commits of the repository name it as a co-author.)
`docs/INSTRUCTIONS.md` in the repository has their instructions, word for word. The *author* wrote the family. The
*reviewer* solved seven turns with its own design, but not blind, because it had read a summary by the author. It tried
plausible wrong solutions on the checks, and repaired most of what it found unfair, unclear or too weak. What it left
open stands in its published notes.

The *blind solver* got the starting repository and the messages, but no check and no solution. It was told to open the
messages one at a time. It solved eight turns. The others repeat one of their messages or differ from it only in the
words under test. The record of its tool calls shows that it never opened the folder of the family. But it was not
completely unprepared. Its instructions said that there are checks which it must not look at, and asked it to think
about edge cases. It also had our notes for contributors, which describe the benchmark in general terms, and two of the
solvers worked on two families each.

BLIND
