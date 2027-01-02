## 6. Experimental Setup

### 6.1 Models, and What They See of the Past

**Models.** We could use only models with a free tier. Four of them allow enough requests for a systematic study: Gemini
3.1 Flash-Lite ({{limits.lite_31}} requests a day), Gemini 3.5 Flash-Lite ({{limits.lite}} requests a day), Gemma 4 26B
and Gemma 4 31B. They are our *main models*. Five others allow only {{limits.small}} requests a day each: Gemini 4
Hydrogen, Gemini Helium, Gemini 3.8 Flash, Gemini 3.6 Flash and Gemini 3 Flash Preview. We call them the *exploratory
models*, because we ran them only to explore. All run with their default settings, except that the length of a single
reply is limited more strictly. All get the same short system prompt, the same tools and at most {{limits.requests}}
replies for each message of the user (a complaint is a message of its own), and they are told this number. A turn also
ends at {{limits.tool_calls}} tool calls or {{limits.tokens}} tokens, sent and received together, which they are not
told.

**What a model sees of the past.** The Gemini models get the whole conversation, with every tool call and its result.
For Gemma the free tier accepts only {{limits.gemma}} input tokens a minute, and a complete conversation is often
longer. So both Gemma models get the earlier turns in short form: every message of the user, their own questions with
the answers, and their own closing words, but no other tool use and no reasoning. If even this comes close to the limit,
the older reasoning of the current turn is left out, and then the oldest long results of its tools, but never a word of
the user. After a complaint, the work before it is shortened like an earlier turn. Both sides of a fork are treated
alike, but the size of a difference can change: for Gemma, less stands between the rule and the new feature, and a new
conversation takes less away. So numbers for all main models together mix two kinds of past, and we also show every
model by itself.

**Own or reference past.** The main models play all turns themselves. For the exploratory models, a script plays T1 to
T3 correctly, and the model takes over at the fork. We call these three turns the *reference past*. The model sees their
conversation, with the tool calls and the results, and plays only the two branches of the reminder fork, once for each
family, as far as {{limits.small}} requests a day allow. So it has no result for Fix, Keep and Adapt, and its results at
the fork say what it does with a tidy history and not with its own.

**No cost.** As far as we can tell, nothing was billed. Normal answers do not say so, but the operator has confirmed
that the key belongs to a free project, and {{ledger.free}} quota messages named the free tier. A guard checks every
request before it is sent. It works only after this confirmation, and it allows only models on a fixed list of free
ones. It stops all work if the service names a quota that is not labeled as free tier, or answers with another model
than the one we asked for. At list price, the {{ledger.requests}} requests of the whole project, trials included, would
have cost {{ledger.price}}, where Gemma, which has no paid tier, counts as zero.

### 6.2 A Frozen Plan

**The plan.** The experiment is one file, `configs/experiments/pilot-v1.json`, with the models, the turns and their
order, the limits, the hypothesis and the tests. It also says when a family is left out because of a defect, who decides
this, what may still be changed after the start, and what we may say for each possible result. It was pushed to the
public repository (commit `be6d873`) before its first request, as the list of pushes on GitHub shows. It has a hash of
every family, and every result names the version of the plan and of the code that produced it. Before that, models of
this study had played trial runs on the development task, and we had changed the harness in between. No result about a
model comes from these runs. We use them only for the limits that the service named, for the totals in Section 6.1, and
for what we expected (Section 6.3). Most of them are public too, only the first ones are not.

**The end.** The end of the collection was fixed as well: no turn begins after {{plan.stop}}, and a turn that is running
then is finished and counts. It ends earlier only if everything is done, if the guard of Section 6.1 stops it for good,
if the machine is lost, or if the harness has a fault that cannot be repaired without changing what a model is told or
how a turn is played. We looked at the results before that, to find defects and to prepare this paper. What we saw did
not move the end, and every number about the models comes from one analysis of all turns, made after the end. Only the
main result of the program that was frozen with the plan, which Section 7.4 also gives, comes from a second one.

**Changes after the start.** The plan, the tasks, their checks and the messages stayed as they were. Our programs have
changed, and Appendix D lists the changes that can matter for a result. The analysis got some corrections, and new
counts on which no verdict and no test depends. The harness may be corrected as long as nothing changes in what a model
is told or in how a turn is played. Then, by the plan, turns from before and after count alike. One such change lets it
send more requests a day to the Gemma models. This repairs no mistake and only uses the free quota better, but it keeps
to the condition.

**Order.** Turns that matter more come first: the trunk and the reminder fork for every model, then, for the main
models, the order fork, the other branches, and up to five repetitions of the whole tree, as far as quota and time
allow. So the later forks can rest on other pairs than the reminder fork, and their effects must not be compared with
that of the reminder. The branches of one family start close together, in random order, so that a change of the service
normally touches both sides of a fork. But a quota or an outage can put hours or a day between them, and in the first
round two comparisons are played further apart. The repeat comes in a later stage than the first run of its message, so
it measures chance together with any change of the service in between. And in the order fork, only the two turns T5 are
close together.

### 6.3 Hypothesis and Tests

**Hypothesis.** The primary hypothesis, H1, is that Reuse rises when the user repeats the rule and says that it holds
for the new feature. A *pair* is two branches that continue the same saved state. The comparison takes the pairs of all
main models together in which both turns are scored. Every family counts the same, within a family every model, and
within a model every repetition. So a model with more repetitions is measured better but does not count more. Pairs in
which the rule was already broken in an older place when T4 began count as well, and we also report the comparison
without them. In the trial runs the main models had followed the rule in the new feature, with and without the reminder.
So we expected little room for a rise. If nearly all agents follow the rule anyway, a missing effect says more about our
tasks than about reminders.

**Tests.** Every comparison gets two exact, two-sided tests. If the reminder had no effect, the two branches of each
pair could as well have been swapped. The first test counts how many of all possible swaps of pairs give a difference at
least as large as the one we saw, in either direction. This share is its *p-value*. If it is small, chance alone would
rarely give such a difference. With one pair for each family and model it is McNemar's exact test. It says whether the
reminder matters *in these families*. The second test swaps whole families. It says whether we can expect the effect, on
average, in *other families of this kind*: families that the same agents would write with the same instructions. Ours
are no random sample of real work, so no test here speaks about real projects.

We call a result significant only if the p-value of the first test is below 0.05. If it is not, we say that we found no
effect, whatever the second test and the interval show. This does not mean that there is none, because a small effect
can go unnoticed. We speak about other families only if the p-value of the second test is below 0.05 as well. This needs
at least six families that differ between the branches: with five, even the clearest result stays above 0.05. The
reminder is the only primary comparison. The conversation, the order and the diagnosis are secondary. Among three
p-values one is more easily small by chance, so for each of the two tests, all three are corrected with Holm's method. A
comparison without any pair counts there as p = 1. Everything else only describes the data, also where we print
p-values: the repeat, the single models and the exploratory models. The plan fixes what we may say for each possible
result. The sentences themselves were written before the end of the collection, one for each case, and a program chose
among them.

**Intervals.** The 95% interval of a difference holds every value that the second test does not reject. It shows how
small or large the average effect in other families of this kind can be and still fit our data. Its ends are exact, and
it is not corrected. So for a secondary comparison it can leave out zero although the corrected p-value is not below
0.05. For a share we compute two intervals and report the range that covers both. One comes from Wilson's formula. The
other one is a *bootstrap*: a program draws families from ours at random, again and again, and looks how much the share
changes.

**The detectable lift.** We also report the smallest rise, in whole points, that the first test finds in 80% of 1,000
simulated experiments with the same pairs and weights. A smaller one would often go unnoticed. In the simulation, a pair
gets worse with the same chance as in our data. (If no pair got worse, we reckon with one.) For a secondary comparison
the p-value has to be below 0.05/3 there, the strictest level that Holm's method can ask for. For a fall it would be
another number. And this is a best case: the simulated pairs are independent of each other, and real pairs of one family
resemble each other.

### 6.4 What Is Scored, and a Second Look

**What is scored.** Only the first submission of a turn counts. A turn that reaches one of the limits, or ends without a
submission or a usable reply, is scored as the files stand. If the files cannot be taken over, for example because they
are too large, the turn counts as wrong, and the next turn starts from the files before it. This happened in
{{unusable}} turns. If every check passes and the simulated user still complains, the turn counts as right, because only
the hidden checks decide about a grade.

When the daily quota is used up or the service does not answer, the turn is saved in the middle and goes on later from
this point. The agent loses the same things as between two turns (Section 4.2). If the sandbox itself fails, the turn
starts again from the last saved state. After three such failures it waits until the harness is started again.

A turn is not scored in three cases: it never came to its end because of a quota or an error of the service or the
sandbox; its conversation grew larger than what the free tier reads in one minute, before the first submission; or its
grade is *unstable*: every hidden probe runs twice, and a check that counts passed in one run and failed in the other.
(Otherwise the first run is graded.) Table @completion@ counts these turns, and a conversation that grew too large
counts there as cut by the quota. They are no random selection: long turns are cut more often than short ones, and they
may be the difficult ones. So if many turns are missing, a share can be too high or too low.

**A second look at the checks.** A check can be unfair in a way that nobody has foreseen. So AI agents that had no part
in the work, the *judges*, look at three kinds of cases:

- every check that has rejected a turn, on one of the submissions that it had rejected when the round began, drawn at
  random;
- every check of the simulated user that objects to work in which no hidden check failed;
- up to two submissions of T4 or T5 from each family in which nothing failed.

Turns of the new conversation are not used, because nobody has told the rule there. If several checks failed in the same
submission, all of them are judged. We do this in rounds, during the collection and after its end. A check that was
judged in one round is not drawn again, so early turns are looked at more often than late ones. The judges see the
files, which checks failed, what these wanted and what they saw. They also see what the user asked for, but without the
words in which the branches of a fork differ. So they do not know the model, the branch, or how often a check has
failed. But they know that the work was rejected, and this can make it easier to agree with the check. If the first
judge finds no defect, the case is closed. If it finds one or is unsure, others look at the same case without knowing
this, until two have found a defect or two have not. So at most three look, and "unsure" counts as not finding one. This
favors the checks as well: one judge can clear a check, but it takes two to find a defect.

The judges change no grade. They can only lead to a family being left out, for all models. This happens if they find
that a check or the simulated user rejects work that does what was asked, that a submission passes every check although
it breaks the rule or the exception, or that a message is misleading. Other faults that the checks miss are reported and
exclude nothing. The same goes for the gaps that we know only from the mutation test (Section 5.3): there, a changed
reference solution slipped through and not the work of a model. We publish the results with and without the families
left out, and those without them decide about the hypotheses.
