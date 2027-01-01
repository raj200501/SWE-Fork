## 6. Experimental Setup

**Models.** We could use only models with a free tier. Four of them allow enough requests for a systematic study: Gemini
3.1 Flash-Lite, Gemini 3.5 Flash-Lite ({{limits.lite}} requests a day), Gemma 4 26B and Gemma 4 31B. They are our *main
models*. Five others allow only {{limits.small}} requests a day each: Gemini 4 Hydrogen, Gemini Helium, Gemini 3.8
Flash, Gemini 3.6 Flash and Gemini 3 Flash Preview. We ran them as well, but only to explore. All models run with their
default settings, including their default amount of reasoning. Only the length of a single reply is limited more
strictly than by default. All get the same short system prompt and the same tools, at most {{limits.requests}} replies
for each message of the user, and they are told this number. A turn also ends at {{limits.tool_calls}} tool calls or
{{limits.tokens}} tokens, sent and received together. The models are not told these two limits.

**What a model sees of the past.** The Gemini models get the whole conversation, with every tool call and its result.
For Gemma this is not possible: the free tier accepts {{limits.gemma}} input tokens a minute, and a complete episode is
longer than that. So both Gemma models get the earlier turns in short form: every message of the user, their own
questions with the answers, and their own closing words, but no other tool use and no reasoning. They have to open a
file again to see what is in it. If a single turn comes close to the limit, its older reasoning is left out, and then
the oldest results of tools, but never a word of the user. This is the same in all branches, so both sides of a fork are
treated alike. But it can change how large a difference is. For Gemma, less stands between the rule and the new feature,
and a new conversation takes less away. So numbers for all main models together mix two kinds of past, and we also show
every model by itself.

**Own or reference past.** The main models play all turns themselves. For the five others, a script plays T1 to T3
correctly, and the model takes over at the fork. It sees a conversation with the tool calls and the results of a
successful past. These models play only the two branches of the reminder fork, once for each family. This needs fewer
requests. But such a model has no result for Fix, Keep and Adapt, and its results at the fork say what it does with a
tidy history and not with its own.

**A frozen plan.** The experiment is one file with the models, the turns, their order, the limits, the hypothesis and
the tests. It also says which families are left out because of a defect, who decides this, what may still be changed
after the start, and how each possible result of the test is worded. It was committed to the public repository before
its first request. Before that, models of this study had played trial runs on the development task, and we had changed
the program in between. The trial runs are public too, and no result in this paper comes from them. The families are
pinned by a hash of their content. The program refuses to start if the plan, the families or its own code have changes
that are not committed. Every result names the version of the plan and of the code that produced it, and the analysis
refuses results of another plan. Collection stops at a fixed time, or earlier if everything is done. We looked at the
results before that, to find defects and to prepare this paper. What we saw did not move the end, and every number about
the models comes from one analysis of all turns, made after the end.

**Order.** Turns that matter more come first, so that a quota that ends early costs the less important ones. First,
every model plays the trunk and both branches of the reminder fork in all families. Then the main models play both paths
of the order fork, then the other branches, and then they repeat the whole tree, up to five times. The branches of a
fork run next to each other in random order, so that a change of the service touches both. In the first round there are
two exceptions. The second copy of the placebo is played in a later stage than the first copy, so it measures chance
together with any change of the service in between. And in the order fork only the two turns T5 are close together.
Later forks can lose more pairs to a quota. They can rest on other pairs than the first one, and must not be compared
with it.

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
They use the same two tests, and for each test the three p-values are corrected with Holm's method. Everything else only
describes the data: the placebo, whose two branches are the same by design, the single models, and the models that we
ran to explore. Table @forks@ shows p-values for them too, but without any correction, and we claim nothing from them.

**Intervals.** The interval of a difference holds every value that the test over families does not reject, so the two
never contradict each other. The interval of a share is made from two, Wilson's interval and that of a bootstrap over
families. It goes from the lower of their two lower ends to the higher of their two upper ends. We also report the
smallest difference that the primary test finds in 80% of simulated experiments with the same pairs and weights. This is
a best case: the simulated pairs are independent of each other, and real pairs of one family resemble each other.

**Quotas and outages.** When the daily quota is used up or the service does not answer, the turn is saved in the middle
and goes on later from exactly this point. The answers so far are kept, and only the agent's running processes are lost.
If the sandbox itself fails, the turn starts again from the last saved state. After three such failures it waits until
the program is started again.

**What is scored.** Only the first submission of a turn counts. A turn that reaches one of the limits, or ends without a
usable reply, is scored as the files stand. If the files cannot be taken over, for example because they are too large,
the turn counts as wrong. If every check passes and the simulated user still complains, it counts as right, because the
complaint comes after the first submission. A turn is not scored if it never came to its end because of a quota or an
error of the service or the sandbox, if its conversation grows larger than what the free tier reads in one minute, or if
a check that counts comes out differently when its probe runs again. These cases are counted by cause (Table
@completion@). They are no random selection: long turns are cut more often than short ones, and they may be the
difficult ones. So if many turns are missing, a share can be too high or too low.

**A second look at the checks.** A check can be unfair in a way that nobody has foreseen. So every check that has
rejected a turn is judged once more, on one rejected submission drawn at random. We do this in rounds, during the
collection and after its end. The same happens with every complaint of the simulated user about work in which no check
failed, and with two submissions of each family in which nothing failed. The judges are AI agents that had no part in
the work. They see what the user asked for, the files and the check, but not the model, the branch or any result. If the
first judge finds a defect or is unsure, others look at the same case without knowing that, until two agree. A family is
left out for all models if one of its checks rejects work that does what was asked, if work that breaks the rule or the
exception passes every check, or if a message is misleading. Other faults that the checks miss are reported and exclude
nothing. We publish the results with and without such families, and those without them decide about the hypotheses.

**No cost.** A guard checks every request before it is sent. It allows only models on a fixed list of free ones and
wants a confirmation by the operator that the key belongs to a free project. It stops all work, in every process, if the
service names a quota that is not labelled as free tier, or if it answers with another model than the one we asked for.
Normal answers do not say whether they are billed. Our evidence is that {{ledger.free}} quota messages named the free
tier. For the whole project, trials included, we sent {{ledger.requests}} requests. In the paid tier they would have
cost {{ledger.price}} at list price, where Gemma, which has no paid tier, counts as zero.
