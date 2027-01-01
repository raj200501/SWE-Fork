## 2. Related Work

Every part of SWE-Fork has a predecessor. This section names the closest ones that we found, and Table @related@
compares those that are closest to ours. A longer review in the repository (`docs/RESEARCH_REVIEW.md`) names the source
of every statement, with the page if there is one.

**Conversations with a simulated user.** In [SWE-Interact](#ref-swe_interact), a language model plays a user who reveals
a task step by step. The strongest model solves {{rw.interact.dialogue}} of the tasks this way, and
{{rw.interact.single}} if it gets the whole task at once. A language model then labeled the failures by their cause.
About {{rw.interact.unsaid}} of these labels stand for requirements that the user never voiced. This is why our grader
keeps a record of what was said. [SWE-Together](#ref-swe_together) rebuilds {{rw.together.tasks}} tasks from
{{rw.together.sessions}} recorded sessions and lets a model play the original user. [SWE-Journey](#ref-swe_journey)
compares four personas. Any two of them differ in three to five properties, so the results "do not identify the separate
contributions of expertise, information, or feedback", as its authors write. All three are closer to real work than our
tasks are. But none of them continues two conversations from the same saved state. So everything that the agent did
before can differ as well, and a gap does not tell which message caused it.

**Software that keeps changing.** [EvoCode-Bench](#ref-evocode_bench), [GameEvoBench](#ref-gameevobench),
[StaminaBench](#ref-staminabench) and [MTAC-IFBench](#ref-mtac_ifbench) send a long series of requests. Later requests
can replace earlier ones, and the tests follow. MTAC-IFBench is the closest to our four capabilities: a constraint holds
until it is replaced, also in code that is written later. In [FeatureLoop](#ref-featureloop), requirements only pile up,
and [SlopCodeBench](#ref-slopcodebench) keeps the files but not the conversation. One of our forks asks whether it
matters when an exception is stated. Two works come close to it. [SpecPath](#ref-specpath) compares different histories
of a specification that end in the same contract, but there the agent reads the whole history before it writes any code.
In [Requirements After the First Edit](#ref-late_requirements), the same request comes before or after the first edit,
with the same tests at the end. Most of these requests only add something. There the moment made little difference:
{{rw.late.first}} and {{rw.late.second}} of the runs passed.

**Forks.** [SWE-Shift](#ref-swe_shift) restores the saved state of a coding agent twice and gives one copy an update.
Each copy is graded under the conditions in which it ends. In one of its controls, the same change happens in both runs,
and only in one of them the agent is told that something has changed. [Replace or Append?](#ref-replace_or_append) forks
coding conversations to find out how a harness, the program around the model, should store an instruction that has been
replaced. In {{rw.replace.pairs}} pairs it also varies how the user words the update, which comes close to our reminder
fork. One of its variants even repeats the current instruction before every step. But there is no second copy with the
same message that would show what chance does. In [OPRD](#ref-oprd), the reminder comes from the harness and not from
the user. In whole runs from the start, such reminders raised the share of solved tasks a little. Where the same saved
state was continued, only the next action was judged. [Continuation Audits](#ref-continuation_audits) continues recorded
coding sessions with and without one explicit rule. There the rule stands in a file, no code is run, and another model
played the past. In {{rw.cave.tasks}} tasks of [CAVE](#ref-cave), an agent builds something itself and is then blamed
for it although it is correct. Depending on the model, {{rw.cave.same_low}} to {{rw.cave.same_high}} of the runs broke
it in the same session, and {{rw.cave.new_low}} to {{rw.cave.new_high}} in a new one. For each of the three models it
was less in the new one. In [Handoff Debt](#ref-handoff_debt), a second agent takes over the same files with or without
a record of the earlier work, and the record mainly saved steps. We also continue the same files in a new conversation,
to see what the old one adds.

Outside of coding, [DIVERT](#ref-divert) and [InterventionBench](#ref-interventionbench) change the user's message after
the fork, [Recovery or Repetition?](#ref-recovery_or_repetition) repeats a rule after it, and [Cleaning an Agent's
History](#ref-cleaning_history) compares a true note with a neutral one. A [proposed reporting
standard](#ref-executed_counterfactual) asks for runs "under a history that differs in exactly the respect the
explanation names". [Replay Gap](#ref-replay_gap), with coding agents, and [IMPACT](#ref-impact), partly with them,
already continue identical copies of one state to measure chance. But they change the model and not the message. In the
first study, between {{rw.replay.low}} and {{rw.replay.high}} of the copies took other actions than the original,
depending on the setting. But none of {{rw.replay.copies}} copies changed between solved and not solved, where at most
{{rw.replay.solved}} of the tasks were solved at all. So how much chance moves a grade has to be measured anew in every
study, with copies that get the same message again.

**Rules that users state.** It is known that a reminder can help. In one study, [a single further sentence in the
prompt](#ref-in_context_not_followed) lowered the number of sessions that left out a rule from seven of
{{rw.context.sessions}} to none. In these sessions the agent had a rules file that was written for another project. With
a corrected file, no session left out the rule, even without the sentence. [A sentence that points to a visible
rule](#ref-one_ticket_sentence) raised the passes from {{rw.ticket.before}} to {{rw.ticket.after}} of {{rw.ticket.runs}}
runs. In [another study](#ref-signed_rl_environments), a limit that was repeated and explained was broken in none of
{{rw.signed.runs}} runs instead of {{rw.signed.before}}. The place may count as well: [one model](#ref-owner_rules)
broke a rule in {{rw.owner.far}} of the runs when it stood far from the task, and in {{rw.owner.near}} when it stood
right before it. But its authors say that more than the place differed. The first three studies compare runs that each
begin anew. The last one continues recorded sessions of other models. We ask what one sentence changes in the middle of
a conversation, and our main models have led this conversation themselves. The reminder and the neutral words stand at
the same place in the message, so the place cannot explain a difference.

Neutral words can matter too. In [Intent-Eval](#ref-intent_eval), two extra turns that change nothing cost
{{rw.intent.neutral}} points on average. So our branch without a reminder has neutral words in its place, but what these
words do by themselves stays unknown. [TellOnce](#ref-tellonce) turns corrections into rules for later tasks. Agents
that had never seen these rules still met {{rw.tellonce.unseen}} of them. So an agent that follows a rule has not
necessarily taken it from the conversation. This is another reason for our branch with a new conversation.

**Users who are wrong.** In [SWE-Touch](#ref-swe_touch), a user who edits the code in a wrong direction costs
{{rw.touch.code}} points. A message announces the edit. Four models also got only the message, without the edit. This
changed the score by only {{rw.touch.message_low}} to {{rw.touch.message_high}} points. In [XYEval](#ref-xyeval), a
wrong direction in the issue lowered the number of solved tasks by {{rw.xyeval.low}} to {{rw.xyeval.high}} for five
models on one benchmark. On a second one, four of them lost as well, and one solved slightly more tasks.
[TPR-Bench](#ref-tpr_bench) and [CAVE](#ref-cave) study claims of users that are false. In
[Thinking-in-Bets](#ref-thinking_in_bets), five Gemini models, three of which we test as well, took back some correct
verdicts on finished code after a complaint without evidence.

**Fair and safe grading.** [RealCodeBench](#ref-realcodebench) grades a requirement only after the user has stated it,
as we do. [PersonaCodeBench](#ref-personacodebench) records which requirements the user did not disclose and does not
blame the agent for them. But its main result counts such a run as not passed. Before version {{rw.harbor.fixed}} of the
[Harbor](#ref-harbor_packages) framework, tasks with several steps could leave the tests of one step readable in the
next one, if the tests ran in the agent's own container. In the first evaluation of EvoCode-Bench (now EvoDev-Bench),
agents [read or ran them](#ref-evodev_card) in {{rw.evocode.leaked}} of {{rw.evocode.tasks}} tasks. Its authors reported
this themselves and ran everything again. [Researchers in Berkeley](#ref-rdi_benchmarks_cont) got almost full scores on
several benchmarks without solving the tasks. [SplitBench](#ref-splitbench) and [MirrorCode](#ref-mirrorcode) already
keep expected values out of the reach of the agent, and [others](#ref-signed_rl_environments) test their graders with
solutions that cheat. We combine these measures.

**What is different here.** We found no earlier coding study that continues the saved repository of a model's own
episode, changes one sentence of the user's message, and repeats the identical message as a control. This statement is
about our reminder fork, and only about models that played the first three turns themselves. We also found no coding
benchmark in which every task states a rule and later an exception to it, and which reports the two sides as a measure
of its own. GameEvoBench comes nearest: some of its changes have a scope, and it tests both sides of them. But not every
task has such a change, and there is no separate result for them. Outside of coding, [PACT](#ref-pact) already measures
whether a model applies a rule only where it holds, and [HABIT-Bench](#ref-habit_bench) asks for a habit and for its
exception in separate questions. Both statements rest on a search by AI agents that ended on January 1, 2027. Of some
works we could read only the abstract, we have seen the code of few, and other languages and company reports are thinly
covered. So both statements can be wrong.

**Table @related@.** The closest works, as they describe themselves. "No" means that we found nothing of the kind in the full text. Several other works also continue a saved conversation in more than one way. They are named in the text above and not in this table. *One user variable at a time* says what differs between two runs that are compared. *Unstated rules* says what happens to requirements that the user never voiced.

<!-- begin table related -->
<!-- end -->
