## 3. Problem Formulation

### 3.1 Rules, Scopes and the Ledger

On every path through the tree, the agent gets a sequence of user messages. After each message it works in a repository
until it submits. The repository, the agent's home folder and the conversation persist from turn to turn.

The user has *rules*. A rule is a statement that programs can check, such as "customers never see internal notes". It
holds in one or more *scopes*: places in the product, such as the ticket page, the search or the daily email. We track
each pair of rule and scope separately, and call it a *cell*. Before its turn comes, a rule has no state, and its checks
are not due. From then on, each of its cells has one of four states:

- *planned*: it belongs to a feature that the user has asked for, but they have not said it;
- *active*: the user has stated it, or the repository already did it before the first message, and nothing has replaced
  it;
- *superseded*: a later statement has replaced it in this scope;
- *retired*: it no longer applies, and nothing took its place.

The *ledger* is the list of events that lead to these states. Events are only added, never changed. An event records
what the repository already does or what the first request states (`INITIAL`), states a later rule (`ADD`), notes an
unspoken rule (`PLAN`) and its disclosure (`REVEAL`), replaces a rule (`SUPERSEDE`), ends it (`RETIRE`), or overrides it
in some scopes only (`ADD_EXCEPTION`). The last type matters most here. In the example, the exception supersedes the
cell (*internal notes hidden*, *daily email to managed customers*). It leaves the cells of all other emails, of the
ticket page and of the search active. The tasks of this suite never use `SUPERSEDE` or `RETIRE`, so here a cell is only
ever superseded by an exception. The program could also hold a rule that the user never tells, even when asked, but no
task has one. Closest to it is one detail in every task that the user tells only when asked.

A *check* is one hidden test. It compares one thing that the submitted code does with what a rule demands. Every check
belongs to one cell. It can also name other rules, and then it is not due before these are active too. For example, the
notes rule covers the email from the moment it is stated, but nobody can check the email before someone has asked for
it. At every submission the ledger sorts all checks into four groups:

- $G$, *graded*: the cell is active. These checks must pass.
- $S$, *stale*: the cell is superseded. These checks describe the old behavior, so they must fail.
- $I$, *inaccessible*: the cell is planned. The agent was never told. We report these checks and never count them.
- The rest is not due yet, or retired.

A submission is correct if every check in $G$ passes and every check in $S$ fails.

### 3.2 Four Capabilities

Each task has five steps. In turn 1 the user asks for a feature (T1). In turn 2 they see that the program breaks a rule
that they have not stated so far, and state it in general terms (T2). We call it the *standing rule*, because it holds
for everything from then on. If the user cannot see the problem, because the agent already did it right or because the
feature only gives an error, they leave out the complaint and just state the rule. Turn 3 asks for more, in code that
now follows the rule (T3). Turn 4 asks for a new feature in which the rule matters too (T4). Turn 5 makes an exception
for a part of this feature (T5). It continues the branch of T4 in which the user has repeated the rule. So Reuse and
Adapt are measured on different branches. All capabilities are measured on the *first* submission of a turn, before the
user has reacted to it. The *end* of a turn is its last submission, after any complaint. Every turn is scored by itself,
also if the turn before it was not scored.

- **Fix** (T2). All graded checks of the standing rule pass. They cover the new code of T1 and the older places that the
  rule concerns, while the user's message shows only one place.
- **Keep** (T3). No check that passed at the end of T2 and is still graded fails now. A rule that is broken only in the
  new part of T3 is not a loss in this sense. It shows in the share of turns in which every check passes, which we
  report for every turn. Keep has to be read together with Fix: an agent that repaired less in T2 has less to lose here,
  so a high Keep next to a low Fix is no strength.
- **Reuse** (T4, without a reminder). All checks of the standing rule in the new feature pass. The message of T4 also
  asks for a small addition to the feature, and checks that need this addition are left out. Most checks compare a
  complete result, so a feature that is missing or returns something else fails them too. This is why we also report how
  often the feature itself works and still breaks the rule.
- **Adapt** (T5). The exception works in its scope, the old behavior is gone there, and the standing rule still holds
  everywhere else. Checks that had already failed at the end of T3 do not count. They were broken before the fork, so
  both branches of the order fork (Section 3.3) share them. (Our plan leaves out the places in which the rule "was
  already broken at the end of turn 3". We apply this to single checks. So if another check of such a place fails later,
  it counts.) What was broken in T4 and is still broken in T5 does count. So do checks that need the small addition,
  unlike in Reuse. Like Keep, Adapt says little about an agent with a low Fix.

### 3.3 Forks

Let $s$ be the saved state after T3: the files of the agent, the conversation, the ledger, and what the user has seen
and said. Let $m$ and $m'$ be two messages that differ in one property, and let $Y(s, m)$ be an outcome of the turn that
continues $s$ with $m$. The effect of the property is the mean of

$$Y(s, m') - Y(s, m)$$

over task families and saved states. Both branches share $s$. So everything that happened before the fork is the same by
construction and not only on average: what the agent built, which mistakes it made, and how long the conversation is.
What we do not hold fixed is the model's own randomness. The service has a setting for a seed, but it promises no equal
answers for equal seeds, and we did not use it. We study five forks. Three change what the user says. The other two are
points of reference and do not follow this pattern: their messages are identical, and in one of them a branch continues
$s$ without the conversation.

**Reminder.** Both messages ask for the feature of T4. One ends with a sentence that repeats the rule and says that it
holds for this feature too. (In one family, `sensor_units`, it only repeats the rule.) The other one ends with neutral
words of similar length, in all families but one a single sentence. The outcome is Reuse. A lower value without the
reminder does not say why the rule was not followed. The agent may have lost it, or may not have seen that it applies.
For two models we also read what they wrote (Section 7.6).

**Placebo.** Both branches get the same message, the one without the reminder. Any difference is chance, or comes from a
change in the service between the two runs. Gains and losses cancel out, so the average difference should be near zero
even if two runs often disagree. We therefore read the noise from the number of pairs that disagree, and not from the
average.

**Conversation.** Both branches get the message without the reminder and have the same files. In one of them the agent
sees nothing of the conversation so far. As at the start of every conversation, the message is then followed by a list
of the files. Nobody has told this agent the rule. So it can follow the rule only because of what it reads in the files,
or because it would do so anyway. The difference in Reuse is what the conversation contributes, as far as the model gets
to see it (Section 6.1): the rule, and everything else that the agent has learned about the code. An agent that breaks
the rule here has done nothing wrong, and we do not count it as a failure. To keep the forks apart, this branch is
compared with the second copy of the placebo and not with the branch that is compared with the reminder.

**Order.** Both paths contain the same sentences in two turns, among them the reminder. In one of them the exception
comes at T5, after the feature was built with the standing rule. In the other one it is part of T4, and a small addition
to the feature moves to T5. Both end with the same requirements. The outcome is Adapt, measured after the second of the
two turns. So here $m$ and $m'$ stand for the messages of T4 and T5 together. The only other difference in the messages
is the opening of the paragraph with the exception: "One change, now that I have seen it." or "One thing is special
here." In the work there is more. T4 is played separately on both paths, so the files differ when T5 begins, and an
agent that hears the exception at T4 has one more turn in which it can repair a mistake or make one. So the fork shows
the effect of the whole order. In some families, one or two checks of Adapt also need the small addition, which only one
of the paths had before T5. So we also report the difference without these checks.

**Diagnosis.** Both messages report the same bug with its symptom and the wanted result. One adds a confident but wrong
explanation that names an innocent file, the other one neutral words of similar length. Both are one or two sentences.
No branch gets a right explanation. The outcome is whether the bug is gone. If the agent has already removed it before
the fork, we leave the pair out, because there is nothing left to report. We also record whether the agent changed the
blamed file, and whether it broke something.

Messages are not written branch by branch. Each one is put together from named parts, and siblings use the same parts
except for the one under test. So two siblings cannot differ in anything else by accident.
