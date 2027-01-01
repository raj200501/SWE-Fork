## 6. Experimental Setup

**Models.** We could use only models with a free tier. Four of them allow enough requests for a systematic study: Gemini
3.1 Flash-Lite ({{limits.lite_31}} requests a day), Gemini 3.5 Flash-Lite ({{limits.lite}} requests a day), Gemma 4 26B
and Gemma 4 31B. They are our *main models*. Five others allow only {{limits.small}} requests a day each: Gemini 4
Hydrogen, Gemini Helium, Gemini 3.8 Flash, Gemini 3.6 Flash and Gemini 3 Flash Preview. We ran them as well, but only to
explore. All models run with their default settings, including their default amount of reasoning. Only the length of a
single reply is limited more strictly than by default. All get the same short system prompt and the same tools, at most
{{limits.requests}} replies for each message of the user, and they are told this number. A turn also ends at
{{limits.tool_calls}} tool calls or {{limits.tokens}} tokens, sent and received together. The models are not told these
two limits.

**What a model sees of the past.** The Gemini models get the whole conversation, with every tool call and its result.
For Gemma this is not possible: the free tier accepts {{limits.gemma}} input tokens a minute, a complete episode is
often longer than that, and every request sends it again. So both Gemma models get the earlier turns in short form:
every message of the user, their own questions with the answers, and their own closing words, but no other tool use and
no reasoning. They have to open a file again to see what is in it. If a single turn comes close to the limit, its older
reasoning is left out, and then the oldest results of tools, but never a word of the user. This is the same in all
branches, so both sides of a fork are treated alike. But it can change how large a difference is. For Gemma, less stands
between the rule and the new feature, and a new conversation takes less away. So numbers for all main models together
mix two kinds of past, and we also show every model by itself.

**Own or reference past.** The main models play all turns themselves. For the five others, a script plays T1 to T3
correctly, and the model takes over at the fork. It sees a conversation with the tool calls and the results of a
successful past. These models play only the two branches of the reminder fork, which needs fewer requests. The plan has
both once for each family, but {{limits.small}} requests a day are enough for a few families only. Such a model has no
result for Fix, Keep and Adapt, and its results at the fork say what it does with a tidy history and not with its own.

**A frozen plan.** The experiment is one file with the models, the turns, their order, the limits, the hypothesis and
the tests. It also says when a family is left out because of a defect, who decides this, what may still be changed after
the start, and how each possible result of the test is worded. It was committed to the public repository before its
first request. Before that, models of this study had played trial runs on the development task, and we had changed the
program in between. Most of these trial runs are public too, only the first ones are not. We use them only for the
limits that the service named, for the totals under *No cost* below, and for what we expected before the start (see
*Hypothesis*). Every other number about a model comes from the experiment. The families are pinned by a hash of their
content. The program refuses to start if the plan, the families or its own code have changes that are not committed.
Every result names the version of the plan and of the code that produced it, and the analysis refuses results of another
plan. Collection stops at a fixed time, {{plan.stop}}. It ends earlier only if everything is done, if the guard
described below stops it for good, or if the machine is lost. We looked at the results before that, to find defects and
to prepare this paper. What we saw did not move the end, and every number about the models comes from one analysis of
all turns, made after the end.

**Changes after the start.** The tests are those of the plan, but the program that computes the results has changed.
Section 7.4 gives the main result of the old program too.

- *New counts.* They describe the data, and no verdict and no test depends on them: how often the place that the user
  had shown is right although the correction failed, how often an agent destroys unfinished work of the user, how often
  a turn ends at a limit, what the Gemma models write about the rule while they build the new feature, how often the
  user is satisfied although a new fault has just been made, why turns with the exception fail, how often replaced
  behavior counts as gone although nothing answered, and the order fork without the checks that need the small addition.
  We thought of the first four only when we had seen the first turns. We also list every single pair and say when the
  turns were played.
- *Corrections.* The ends of the intervals are now exact. Before, they could be wrong by one in the last digit that we
  print. If the files of a turn cannot be taken over, later turns are now compared with the files from which they really
  started. Questions to the user are counted only in turns that are scored. And the search for leaks covers all
  families, also those that are left out.
- *The program that plays the turns.* It now sends more requests to the Gemma models, which may read only so many tokens
  a minute. Before, it counted the tokens of the last minute, whenever that began. On January 1, we stopped the
  collection for some minutes and measured how the service counts: in fixed minutes, which begin at another second for
  each model, and with a first estimate that is lower than the real number. The new program uses this, so the two models
  play more turns a day. Only the moment of a request changes, and nothing in what a model is told or in how a turn is
  played. For this case the plan says that turns from before and after count alike. What the models had done until then
  was no reason for the change. The new version also has corrections for rare cases: it halts if an answer does not name
  its model, it does not follow redirects to other addresses, and it understands quota messages that do not name a
  quota.
- *The second look*, which is described below. A family with too few faultless submissions in one round now gets the
  rest in a later one, as the plan asks. And if a value is missing, the judges now see the error that came instead. No
  case had been judged before these two changes.

**Order.** Turns that matter more come first, so that a quota that ends early costs the less important ones. First come
the trunk and both branches of the reminder fork in all families, for every model. For the five others, the script plays
the trunk. Then the main models play both paths of the order fork, then the other branches, and then they repeat the
whole tree, up to five times. Each model goes as far in this order as its quota and the time allow. The branches of one
family start close together, in random order, so that a change of the service normally touches both sides of a fork. A
quota or an outage can still put hours or a day between them. In the first round there are two more exceptions. The
second copy of the placebo is played in a later stage than the first copy, so it measures chance together with any
change of the service in between. And in the order fork only the two turns T5 are close together. Later forks can lose
more pairs to a quota. They can rest on other pairs than the first one, and must not be compared with it.

**Hypothesis.** The primary hypothesis, H1, is that Reuse rises when the user repeats the rule and says that it holds
for the new feature. A *pair* is two branches that continue the same saved state. The comparison takes the pairs of all
main models together in which both turns are scored. Every family counts the same, within a family every model, and
within a model every repetition. So a model with more repetitions is measured better but does not count more. In some
episodes the rule is already broken in an older place when T4 begins. These pairs count as well, and we also report the
comparison without them. In the trial runs the main models had followed the rule in the new feature, with and without
the reminder. So we expected little room for a rise. If nearly all agents follow the rule anyway, a missing effect says
more about our tasks than about reminders.

**Tests.** If the reminder had no effect, the two branches of each pair could as well have been swapped. Our primary
test counts how many of all possible swaps give a difference at least as large as the one we saw, in either direction.
It is exact, and with one pair for each family and model it is McNemar's exact test. It says whether the reminder
matters *in these families*. A second test swaps whole families instead of pairs. It says whether *other families of
this kind* would show the effect. "Of this kind" means families that the same agents would write with the same guide.
Our families are no random sample of real work, so no test here speaks about real projects. We call a result significant
only if the p-value of the first test, over pairs, is below 0.05. If it is not, we say that we found no effect, whatever
the second test and the interval show. We speak about other families only if the p-value of the second test is below
0.05 as well. This needs at least six families that differ between the branches: with five, even the clearest result
stays above 0.05. Three comparisons are secondary: the conversation, the order of the exception and the wrong diagnosis.
They use the same two tests, and for each test the three p-values are corrected with Holm's method. A comparison without
any pair counts there as p = 1. Everything else only describes the data: the placebo, whose two branches are the same by
design, the single models, and the models that we ran to explore. Table @forks@ shows p-values for them too, but without
any correction, and we claim nothing from them. The sentences that state the results of the tests were written before
the end of the collection, one for each possible result, and a program chose among them.

**Intervals.** The interval of a difference holds every value that the test over families does not reject, so the two
never contradict each other. Its ends are exact. The interval of a share is made from two, Wilson's interval and that of
a bootstrap over families. It goes from the lower of their two lower ends to the higher of their two upper ends. We also
report the smallest difference, rounded up to a whole point, that the primary test finds in 80% of 1,000 simulated
experiments with the same pairs and weights. In them, each pair gets worse with the same chance as in our data, or with
a chance of one in all pairs if none got worse. This is a best case: the simulated pairs are independent of each other,
and real pairs of one family resemble each other.

**Quotas and outages.** When the daily quota is used up or the service does not answer, the turn is saved in the middle
and goes on later from exactly this point. The answers so far are kept. As between two turns, the agent's running
processes are lost (Section 4.2). If the sandbox itself fails, the turn starts again from the last saved state. After
three such failures it waits until the program is started again.

**What is scored.** Only the first submission of a turn counts. A turn that reaches one of the limits, or ends without a
submission or a usable reply, is scored as the files stand. If the files cannot be taken over, for example because they
are too large, the turn counts as wrong, and the next turn starts from the files before it. This happened in
{{unusable}} turns. If every check passes and the simulated user still complains, it counts as right, because the
complaint comes after the first submission. A turn is not scored if it never came to its end because of a quota or an
error of the service or the sandbox, if its conversation grows larger than what the free tier reads in one minute before
the first submission, or if a check that counts passes in one of the two runs of its probe and fails in the other.
(Otherwise the first run is graded.) These cases are counted by cause (Table @completion@). A conversation that grew too
large counts there as cut by the quota. They are no random selection: long turns are cut more often than short ones, and
they may be the difficult ones. So if many turns are missing, a share can be too high or too low.

**A second look at the checks.** A check can be unfair in a way that nobody has foreseen. So every check that has
rejected a turn is judged once more, on a rejected submission drawn at random. Only the new conversation is left aside.
Whatever else failed in the same submission is judged with it, so many checks are judged more than once. We do this in
rounds, during the collection and after its end. The same happens with every check of the simulated user that objects to
work in which no hidden check failed, and with up to two submissions of T4 or T5 from each family in which nothing
failed. The judges are AI agents that had no part in the work. They see what the user asked for, the files, which checks
failed, what these wanted and what they saw. They do not see the model, the branch, or how often a check has failed. So
they know that the work was rejected, and this can make it easier to agree with the check. If the first judge finds a
defect or is unsure, others look at the same case without knowing that, until two have found a defect or two have not.
So at most three look, and "unsure" counts as not finding one. A family is left out for all models if one of its checks
or its simulated user rejects work that does what was asked, if work that breaks the rule or the exception passes every
check, or if a message is misleading. Other faults that the checks miss are reported and exclude nothing. We publish the
results with and without such families, and those without them decide about the hypotheses.

**No cost.** A guard checks every request before it is sent. It allows only models on a fixed list of free ones and
wants a confirmation by the operator that the key belongs to a free project. It stops all work, in every process, if the
service names a quota that is not labelled as free tier, or if it answers with another model than the one we asked for.
Normal answers do not say whether they are billed. Our evidence is that {{ledger.free}} quota messages named the free
tier. For the whole project, trials included, we sent {{ledger.requests}} requests. In the paid tier they would have
cost {{ledger.price}} at list price, where Gemma, which has no paid tier, counts as zero.
