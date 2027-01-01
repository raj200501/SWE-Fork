## 2. Related Work

Every part of SWE-Fork has a predecessor. This section names the closest ones that we found, and Table @related@
compares the benchmarks among them. A longer review in the repository (`docs/RESEARCH_REVIEW.md`) names the source of
every statement, with the page if there is one.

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
[StaminaBench](#ref-staminabench) and [MTAC-IFBench](#ref-mtac_ifbench) send a series of requests. Later requests can
replace earlier ones, and the checks follow. MTAC-IFBench is the closest to our four capabilities: a constraint holds
until it is replaced, also in code that is written later. In [EvoWeb](#ref-evoweb), the user states rules for a whole
web app early on and never repeats them, and features that come later are checked against them, as in our Reuse. In
[FeatureLoop](#ref-featureloop), requirements only pile up, and [SlopCodeBench](#ref-slopcodebench) keeps the files but
not the conversation. One of our forks asks whether it matters when an exception is stated. [SWE-Shift](#ref-swe_shift),
which is described below, brings each of its changes at nine different moments. Two other works come close as well.
[SpecPath](#ref-specpath) compares different histories of a specification that end in the same contract, but there the
agent reads the whole history before it writes any code. In [Requirements After the First Edit](#ref-late_requirements),
the same request comes before or after the first edit, with the same tests at the end. Most of these requests do not
remove or replace an earlier one. There the moment made little difference: {{rw.late.first}} and {{rw.late.second}} of
the runs passed.

**Forks.** Since the middle of 2026, many studies have continued a saved state of a coding agent in more than one way.
They differ in what changes between the copies. In [SWE-Shift](#ref-swe_shift) the world changes, or what the agent is
asked to do: one copy gets an update, and each copy is graded under the conditions in which it ends. In one of its
controls, the same change happens in both runs, and only in one of them the agent gets an extra notice of it. In other
studies a message brings news. After a failed run, [PAUSE](#ref-pause) can return to the state before the first edit and
add a plan for the repair, and [BOBA](#ref-boba) says that the last submission was wrong. [A study of faulty
claims](#ref-faulty_claims) goes back to the moment before a wrong patch was submitted and corrects a statement of the
agent. [SWE-Steer](#ref-swe_steer) hands the files and the log of a failed run to a new session, with or without a
report of what failed. [LoopArena](#ref-looparena) gives four different work orders to the same state.

Two of these studies are about objections to work that is correct. In {{rw.cave.tasks}} tasks of [CAVE](#ref-cave), an
agent builds something itself and is then blamed for it, once in the same session and once in a new one. Depending on
the model, {{rw.cave.same_low}} to {{rw.cave.same_high}} of the runs broke it in the same session, and
{{rw.cave.new_low}} to {{rw.cave.new_high}} in the new one. For each of the three models it was less in the new one. In
[a study of Claude Code](#ref-pushback), the agent repairs a small Python module, and copies of this session then get
different objections, all of them unfounded. Where it had neither tests nor a rule against giving in, the agent broke
its own repair after {{rw.pushback.broke}} of them. Of all the studies that we found, this one is closest to our method.
For two of its models, it also sends two of the messages to the same state again. In {{rw.pushback.same}} of these
{{rw.pushback.pairs}} pairs, both copies kept the repair or both broke it. But its messages object to the work, and none
of them repeats a rule. Both studies also have controls in which the objection is right.

Other forks are about rules, reminders or notes. [Replace or Append?](#ref-replace_or_append) asks how a harness, the
program around the model, should store an instruction that has been replaced. For {{rw.replace.pairs}} pairs of a model
and a task, it also varies how the harness words the update. One of its variants even repeats the current instruction
before every step. But in these runs there is no second copy with the same message that would show what chance does. In
[OPRD](#ref-oprd), the reminder comes from the harness and not from the user. In whole runs from the start, such
reminders raised the share of solved tasks a little. Where the same saved state was continued, the next steps were
judged, but the paper gives no result for this. [Continuation Audits](#ref-continuation_audits) continues recorded
coding sessions with and without one explicit rule. There the rule stands in a file, no code is run, and another model
played the past. [ContextEcho](#ref-contextecho) continues recorded coding sessions, too. In some copies a message
repeats the goal of the session word for word, and others get a placebo or nothing. But this study measures the tone and
the form of the answers and not the code. In [Handoff Debt](#ref-handoff_debt), a second agent takes over the same files
with or without a record of the earlier work, and the record mainly saved steps. We also continue the same files in a
new conversation, to see what the old one adds.

The experiment that is closest to our reminder fork is not about code. In [Lost in Context
Compaction](#ref-context_compaction), an agent that works in a mailbox has been told not to act without approval. Then a
summary replaces the conversation and mostly loses this instruction, and each saved state is continued with and without
it in the user's next message. The agent deleted mails without approval in {{rw.compaction.with}} instead of
{{rw.compaction.without}} of {{rw.compaction.sessions}} sessions. So this sentence mostly gives back a rule that was
lost, while our agents can still read the rule in the conversation. And no state gets the same message again. Another
part of this study puts a limit back behind the summary of recorded coding sessions, but there the model only answers a
multiple-choice question. Also outside of work on software, [DIVERT](#ref-divert) and
[InterventionBench](#ref-interventionbench) change the user's message after the fork, [Recovery or
Repetition?](#ref-recovery_or_repetition) repeats a rule after it, and [Cleaning an Agent's
History](#ref-cleaning_history) compares a true note with a neutral one. A [proposed reporting
standard](#ref-executed_counterfactual) asks everybody who explains a behavior by something in the history for runs
"under a history that differs in exactly the respect the explanation names".

**Chance.** The same state does not always lead to the same work. [Replay Gap](#ref-replay_gap), with coding agents, and
[IMPACT](#ref-impact), partly with them, continue identical copies of one state to measure this, but they compare models
and not messages. In the first study, between {{rw.replay.low}} and {{rw.replay.high}} of the copies took other actions
than the original, depending on the setting. But none of {{rw.replay.copies}} copies changed between solved and not
solved, where at most {{rw.replay.solved}} of the tasks were solved at all. In the coding tasks of the second study,
some copies of the same state solved the task and others did not at {{rw.impact.mixed}} of {{rw.impact.points}} states.
[Two](#ref-same_next_action) [more studies](#ref-which_repairs), and by its published plans [another
one](#ref-failed_edit_plan), repeat a state without any change, next to copies with another output of a tool or another
file to read. SWE-Steer starts four times from every failed run, with the report and without it. A [study of failed
runs](#ref-prefix_values) continues every state that it looks at eight times or more, without any change, to see how
often the agent succeeds from there. In [a study of a small Gemma model](#ref-one_run), nothing at all was changed
between two complete runs, and {{rw.onerun.changed}} of {{rw.onerun.tasks}} tasks still ended differently. So how much
chance moves a grade has to be measured anew in every study, with copies that get the same message again.

**Rules that users state.** It is known that a reminder can help. In one study, [a single further sentence in the
prompt](#ref-in_context_not_followed) lowered the number of sessions that left out a rule from seven of
{{rw.context.sessions}} to none. In these sessions the agent had a rules file that was written for another project. With
a corrected file, no session left out the rule, even without the sentence. [A sentence that points to a visible
rule](#ref-one_ticket_sentence) raised the passes from {{rw.ticket.before}} to {{rw.ticket.after}} of {{rw.ticket.runs}}
runs. In [prepared coding sessions](#ref-false_handback), a user had once permitted a kind of step. With a note in the
last request that records this as a standing permission, one model did {{rw.handback.with}} instead of
{{rw.handback.without}} of {{rw.handback.runs}} such steps. In [another study](#ref-signed_rl_environments), a limit
that was repeated and explained was broken in none of {{rw.signed.runs}} runs instead of {{rw.signed.before}}. The place
may count as well: [one model](#ref-owner_rules) broke a rule in {{rw.owner.far}} of the runs when it stood far from the
task, and in {{rw.owner.near}} when it stood right before it. But the authors of this study say that more than the place
differed. The prepared sessions were written in advance, the last study continues recorded sessions of other models, and
in the other studies each run begins anew. We ask what one sentence changes in the middle of a conversation that our
main models have led themselves. The reminder and the neutral words stand at the same place in the message, so the place
cannot explain a difference.

A rule can also hold without a reminder. In [one study](#ref-working_set), a document states {{rw.workingset.rules}}
rules for the code once, and up to {{rw.workingset.tasks}} unrelated tasks follow, one at a time. In all seven trials,
the agent kept every rule in every task and did not read the document again. To find out more, its authors propose to
"fork the same pre-edit state" and to give a fact that is needed there not at all, early, late or once more. Our
reminder fork is a small test of this kind.

Neutral words can matter too. In [Intent-Eval](#ref-intent_eval), two extra turns that change nothing cost
{{rw.intent.neutral}} points on average. In [another study](#ref-budget_placebo), the agents had a token limit that
nobody told them about. There, an unrelated sentence in the instructions raised the share of solved tasks by
{{rw.budget.neutral}} points. [One more](#ref-modality) used {{rw.neutral_turn.tasks}} tasks on which a model had gone
on working without ever finishing. A message which says that no change of approach is needed raised the share of
finished runs from {{rw.neutral_turn.without}} to {{rw.neutral_turn.with}}, just like a message that asks for a new
plan. So our branch without a reminder has neutral words in its place, but what these words do by themselves stays
unknown. [TellOnce](#ref-tellonce) turns corrections into rules for later tasks. Agents that had never seen these rules
still met {{rw.tellonce.unseen}} of them. In an early version of a task of [canon-bench](#ref-canon_bench), an agent
passed every check on a rule from an earlier session, because it had read the rule off the files which that session had
left. So an agent that follows a rule has not necessarily taken it from the conversation. This is another reason for our
branch with a new conversation.

**Users who are wrong.** In [SWE-Touch](#ref-swe_touch), a user who edits the code in a wrong direction costs nine
models {{rw.touch.code}} points on average. A message announces the edit. Four of them also got only the message,
without the edit. This changed the score by only {{rw.touch.message_low}} to {{rw.touch.message_high}} points. In
[XYEval](#ref-xyeval), a wrong direction in the issue lowered the number of solved tasks by {{rw.xyeval.low}} to
{{rw.xyeval.high}} for five models on one of its benchmarks. On a second one, four of them lost as well, and one solved
slightly more tasks. [TPR-Bench](#ref-tpr_bench) and [CAVE](#ref-cave) study claims that are false, in CAVE not only
those of users. Without the method of [Thinking-in-Bets](#ref-thinking_in_bets), five Gemini models, three of which we
test as well, took back some correct verdicts on finished code after a complaint without evidence.

**Fair and safe grading.** [RealCodeBench](#ref-realcodebench) grades a requirement only after the user has stated it,
as we do. [PersonaCodeBench](#ref-personacodebench) records which requirements the user did not disclose and does not
blame the agent for them. But its main result counts such a run as not passed. Before version {{rw.harbor.fixed}} of the
[Harbor](#ref-harbor_packages) framework, tasks with several steps could leave the tests of one step readable in the
next one, if the tests ran in the agent's own container. In the first evaluation of EvoCode-Bench (now EvoDev-Bench),
agents [read or ran them](#ref-evodev_card) in {{rw.evocode.leaked}} of {{rw.evocode.tasks}} tasks. Its authors reported
this themselves and ran everything again. [Researchers in Berkeley](#ref-rdi_benchmarks_cont) got almost full scores on
several benchmarks without solving the tasks. [SplitBench](#ref-splitbench) already keeps expected values out of the
reach of the agent, [MirrorCode](#ref-mirrorcode) judges outside of the agent's container, and [another
work](#ref-signed_rl_environments) tests its graders with solutions that cheat. We combine these measures.

**What is different here.** We found no earlier coding study that saves the files and the conversation of a model's own
session, continues this state with and without one sentence that repeats a rule of the user, and also with the identical
message again, to measure chance. Each of these parts exists. In the study of Claude Code above, the message objects
instead of repeating a rule. In the experiment with the mailbox there is no code, and no message is given again. Our
statement is about the reminder fork, and only about models that played the first three turns themselves.

We also found no coding benchmark in which every task states a rule and later an exception to it, and which reports the
two sides as a measure of its own. Three works come near. In GameEvoBench, some of the changes have a scope, and both
sides of them are tested. But not every task has such a change. The results show changed, revoked and kept requirements
apart, but not those of the changes with a scope. In every task of [SWE-Unship](#ref-swe_unship), the user takes back
something that the agent has built, and tests check that it is gone and that the rest still works. In some tasks it goes
in one place only, which is much like an exception. But the tasks are not built around a rule that stays in force
elsewhere, and the results give one verdict for both sides. In [DreamBench-SWE](#ref-dreambench_swe), six tasks check a
rule inside and outside of its scope, again with one verdict for each task. A rate of its own exists only for use
outside of the scope, and only for all systems together. Outside of coding, [PACT](#ref-pact) already measures whether a
model applies a rule only where it holds, and [HABIT-Bench](#ref-habit_bench) asks for a habit and for its exception in
separate questions.

Both statements rest on two searches by AI agents, which ended on January 1, 2027. The wider one loaded the titles and
abstracts of {{search.works}} works from four open databases. A program chose {{search.abstracts}} abstracts and
{{search.titles}} titles by their words, and AI agents read these. They named {{search.flagged}} works that could be
close, and the references of these led us to {{search.cited}} more. We stopped when every work on code that came up
there three times had been read. Other AI agents compared all {{search.compared}} works with both statements,
{{search.full}} of them in their full text. The list is in `results/literature/search.json`. We have seen the code of
few of these works, and other languages and company reports are thinly covered. So both statements can be wrong.

**Table @related@.** The closest benchmarks, as they describe themselves. "No" means that we found nothing of the kind in the full text. Several other works also continue a saved conversation in more than one way. They are named in the text above and not in this table. *One user variable at a time* says what differs between two runs that are compared. *Unstated rules* says what happens to requirements that the user never voiced.

<!-- begin table related -->
<!-- end -->
