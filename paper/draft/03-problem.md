## 3. Problem Formulation

### 3.1 Rules, Scopes and the Ledger

On every path through the tree, the agent gets a sequence of user messages. After each message it works in a repository
until it submits. The repository, the agent's home folder and the conversation persist from turn to turn.

The user has *rules*. A rule is a statement that programs can check, such as "customers never see internal notes". In
this sense, the request for a feature, the report of a bug and an exception are rules as well. A rule holds in one or
more *scopes*: places in the product, such as the ticket page, the search or the daily email. A *check* is one hidden
test. It belongs to one rule in one scope, and compares one thing that the submitted code does with what the rule
demands there.

The *ledger* is a list of events. Events are only added, never changed. They record for every rule and every scope since
when the rule holds there, whether the user has stated it, and whether an exception has replaced it. At every
submission, the ledger sorts all checks into four groups:

- *Graded* ($G$): the user has stated the rule, or the repository already did this before the first message, and no
  exception has replaced the rule in this scope. These checks must pass.
- *Replaced* ($S$): an exception has replaced the rule in this scope. These checks describe the old behavior, so they
  must fail.
- *Unspoken* ($U$): a detail of something that the user has asked for, which the user tells only when asked. Every task
  of this suite has one. We report these checks, but they do not count in a grade. Once the user has told the detail, it
  is a rule like any other.
- *Not due yet*: the user has not come to this so far, or nobody can check it yet. For example, the rule about notes
  covers the daily email from the moment it is stated, but nobody can check the email before someone has asked for it.

A submission is correct if every check in $G$ passes and every check in $S$ fails. In the example, the exception
replaces the rule about notes only in the daily email to managed customers. The rule stays in force in all other emails,
on the ticket page and in the search.

**The same in symbols.** A pair of a rule and a scope is a *cell*. The events up to a moment give a cell one of four
states: *planned* (it belongs to something that the user has asked for, but has not been said), *active*, *superseded*
(replaced) or *retired* (ended, with nothing in its place). Every check $c$ belongs to one cell. It can also need other
rules, for example the request for the feature in which it looks. Once all of these are active, $c$ is in $G$ if its
cell is active, in $S$ if it is superseded, and in $U$ if it is planned. In all other cases it is not due. If $P$ is the
set of checks that pass, a submission is correct if $G \subseteq P$ and $S \cap P = \emptyset$. The tasks of this suite
use five types of events: `INITIAL` (the repository already does this, or the first request states it), `ADD` (a later
rule), `PLAN` and `REVEAL` (the unspoken detail, and its disclosure), and `ADD_EXCEPTION` (another rule is replaced in
some scopes only). Two more, `SUPERSEDE` and `RETIRE`, can replace or end a rule. No task needs them.

### 3.2 Four Capabilities

We write T1 to T5 for the five turns. In T1 the user asks for a feature. In T2 the user sees that the program breaks a
rule that was not stated so far, and states it in general terms. We call it the *standing rule*, because it holds for
everything from then on. If there is nothing to see, because the agent already did it right or because the feature only
gives an error, the user leaves out this part of the message and just states the rule. T3 asks for more, in code that
should now follow the rule. T4 asks for a new feature in which the rule matters too. T5 makes an exception for a part of
this feature. It continues the branch of T4 in which the user has repeated the rule, so Reuse and Adapt are measured on
different branches.

All four capabilities are measured on the *first* submission of a turn, before the user has reacted to it. The *end* of
a turn is its last submission, after any complaint. Every turn is scored by itself, also if the turn before it was not
scored. And each capability is all or nothing: one failed check is enough to miss it. So its level also depends on how
many checks it has. In the median family these are {{checks.fix}} for Fix, {{checks.reuse}} for Reuse and
{{checks.adapt}} for Adapt, and for Keep all that passed before. So the four shares must not be compared with each
other.

- **Fix** (T2). All graded checks of the standing rule pass, in the new code of T1 and in the older places that the rule
  concerns. The user's message shows only one place.
- **Keep** (T3). What worked at the end of T2 still works: every check that passed then, and that is still graded,
  passes again. If the rule is broken only in the new part of T3, this is no loss in this sense. It shows in the share
  of turns in which every check passes, which we report for every turn. An agent that repaired less in T2 has less to
  lose here, so a high Keep next to a low Fix is no strength.
- **Reuse** (T4). All checks of the standing rule in the new feature pass. As a capability of a model, we report this
  only for the branch without a reminder. In three of the forks below it is the outcome of both branches. The message of
  T4 also asks for the *small addition* of Figure @episode@, for example a first line with the number of tickets in the
  email. Checks that need it are left out here. Most checks compare a complete result, so a feature that is missing or
  returns something else fails them too. This is why we also report how often the feature itself works and still breaks
  the rule.
- **Adapt** (T5). The exception works in its scope, the old behavior is gone there, and the standing rule still holds
  everywhere else. Checks that had already failed at the end of T3 do not count. These faults are older than the fork,
  so both branches of the order fork have them. Faults that the agent made in T4 and did not repair in T5 do count.
  Checks that need the small addition count as well, unlike in Reuse. Like Keep, Adapt says little about an agent with a
  low Fix. (The plan says "except where it was already broken at the end of turn 3". The program that was frozen with it
  goes by single checks and not by whole places, and so do we: if another check of the same place fails only later, it
  counts.)

### 3.3 Forks

Let $s$ be the saved state after T3: the files of the agent, the conversation, the ledger, and what the user has seen
and said. Let $m$ and $m'$ be two messages that differ in one property, and let $Y(s, m)$ be an outcome of the turn that
continues $s$ with $m$. The effect of the property is the mean of

$$Y(s, m') - Y(s, m)$$

over task families and saved states. Both branches share $s$. So everything that happened before the fork is the same by
construction and not only on average. (Two forks differ a little from this form. In the conversation fork, the messages
are the same, and one branch gets only the files of $s$. In the order fork, $Y$ is measured after a second turn.) What
we do not hold fixed is the model's own randomness. (The Gemini API, from here on *the service*, has a setting for a
seed, but it promises no equal answers for equal seeds, and we did not use it.)

Table @tree@ lists all turns of a task, and Table @design@ the five forks that compare them. Three forks change what the
user says. In the other two, both branches get the identical message. They are points of reference.

**Table @tree@.** All turns of one task. The saved state is the end of T3. The last column names the capability that is measured in a turn and the forks that compare it. A fork subtracts its first branch from its second one.

<!-- begin table tree -->
<!-- end -->

**Table @design@.** The five forks. The last column says what our plan uses each one for (Section 6.3).

| Fork | What differs between the two branches | Outcome | Use |
| :--- | :--- | :--- | :--- |
| Reminder | the message of T4 ends with the rule, or with neutral words of similar length | Reuse | primary test |
| Conversation | the agent knows the conversation so far, or only the files | Reuse | secondary test |
| Order | the exception comes one turn after the feature, or together with it | Adapt, at T5 | secondary test |
| Diagnosis | the bug report adds a confident but wrong explanation, or neutral words | the bug is gone | secondary test |
| Repeat | nothing | Reuse | measures chance |

- **Reminder.** The reminder repeats the rule and says that it holds for this feature too. (In one family,
  `sensor_units`, it only repeats the rule.) A lower value without it does not say why the rule was not followed. The
  agent may have lost the rule, or may not have seen that it applies. For the two Gemma models, AI agents also read what
  the model wrote while it worked (Section 7.6).
- **Conversation.** Both branches have the same files and get the message without the reminder. In the new conversation
  it is followed by a list of the files, as at the start of every conversation. Nobody has told this agent the rule. So
  it can follow the rule only because of what it reads in the files, which hold the code written when the rule was
  known, or because it would do so anyway. If it breaks the rule, it has done nothing wrong, and we do not count this as
  a failure. The difference is what the conversation contributes, as far as the model gets to see it (Section 6.1): the
  rule, and everything else that the agent has learned about the code. We compare this branch with the repeat, and not
  with the first run of the same message. So the conversation fork and the reminder fork have no T4 turn in common.
- **Order.** Both paths contain the same sentences in two turns, among them the reminder. If the exception is part of
  T4, the small addition moves to T5, so both end with the same requirements. Only the opening of the exception differs:
  "One change, now that I have seen it." or "One thing is special here." The work itself differs in more ways. T4 is
  played separately on both paths, so the files differ when T5 begins. And an agent that hears the exception at T4 has
  one more turn in which it can repair a mistake or make one. So the fork shows the effect of the whole order. In some
  families, one or two checks of Adapt also need the small addition, which only one of the paths had before T5. So we
  also report the difference without them.
- **Diagnosis.** Both messages report the same bug with its symptom and the wanted result. The explanation names an
  innocent file, and no branch gets a right one. If the agent has already removed the bug before the fork, we leave the
  pair out. We also record whether it changed the blamed file, and whether it broke something.
- **Repeat.** The message without the reminder is sent to the saved state a second time, word for word. (Our plan calls
  this the *placebo*.) Any difference between the two runs is chance, or comes from a change in the service between
  them. Gains and losses cancel out, so we read the noise from the number of pairs that disagree, and not from the
  average difference.

Messages are not written branch by branch. Each one is put together from named parts, and siblings use the same parts
except for the one under test. So two siblings cannot differ in anything else by accident.
