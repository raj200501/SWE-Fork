## 2. Related Work

This section names the closest earlier works that we found, and Table @related@ compares {{rw.works}} of the benchmarks
among them. A longer review in the repository (`docs/RESEARCH_REVIEW.md`) covers more works and gives the source of
every statement, with the page if there is one. Readers who only want to know what we did can go on with Section 3.

Four words are needed here. To *fork* means to continue one saved state of an agent in more than one way. In our
*reminder fork*, two branches get the same request for a new feature, and only one of the two messages repeats the
user's rule. A *repeat* sends the same message to the same state once more. A *harness* is the program around the model,
which runs the tools and keeps the conversation.

**Conversations with a simulated user.** In [SWE-Interact](#ref-swe_interact), a language model plays a user who reveals
a task step by step. The strongest model solves {{rw.interact.dialogue}} of the tasks this way instead of
{{rw.interact.single}} with the whole task at once, while three of the five models lose only {{rw.interact.least}} to
{{rw.interact.most}} points. When a language model labeled the causes of the failures, about {{rw.interact.unsaid}} of
the labels stood for requirements that the user had never voiced. This is why our grader keeps a record of what was
said. [SWE-Together](#ref-swe_together) rebuilds {{rw.together.tasks}} tasks from {{rw.together.sessions}} recorded
sessions and lets a model play the original user. [SWE-Journey](#ref-swe_journey) compares four personas. Any two of
them differ in three to five properties, so the results "do not identify the separate contributions of expertise,
information, or feedback", as its authors write. All three are closer to real work than our tasks. But none of them
continues two conversations from the same saved state, so a gap does not tell which message caused it.

**Software that keeps changing.** [EvoCode-Bench](#ref-evocode_bench), [GameEvoBench](#ref-gameevobench),
[StaminaBench](#ref-staminabench) and [MTAC-IFBench](#ref-mtac_ifbench) send a series of requests, in which later ones
can replace earlier ones, and the checks follow. MTAC-IFBench is the closest to our four capabilities: a constraint
holds until it is replaced, also in code that is written later. In [EvoWeb](#ref-evoweb), the user states rules for a
whole web app early on, and some later features are checked against them, as in our Reuse. In
[FeatureLoop](#ref-featureloop), requirements only pile up, and [SlopCodeBench](#ref-slopcodebench) keeps the files but
not the conversation.

One of our forks asks whether it matters when an exception is stated. For other changes, this has been studied.
[SWE-Shift](#ref-swe_shift) brings each of its changes at nine different moments. [SpecPath](#ref-specpath) compares
different histories of a specification that end in the same contract, but there the agent reads the whole history before
it writes any code. In [Requirements After the First Edit](#ref-late_requirements), the same request comes before or
after the first edit, and the moment made little difference: {{rw.late.first}} and {{rw.late.second}} of the runs
passed. But most of these requests do not replace an earlier one.

**Forks.** Since the middle of 2026, many studies have continued a saved state of a coding agent in more than one way.
They differ in what changes between the copies. In SWE-Shift, the world or the task changes in one copy, and each copy
is graded under the conditions in which it ends. [LoopArena](#ref-looparena) gives four different work orders to the
same state. [PAUSE](#ref-pause) takes a failed run back to the point before its first edit and adds a plan. Failed work
goes on with a verdict in [BOBA](#ref-boba), with a report of what failed in [SWE-Steer](#ref-swe_steer), and with a
corrected claim in [a study of faulty claims](#ref-faulty_claims). In [Handoff Debt](#ref-handoff_debt), a second agent
takes over the same files with or without a record of the earlier work. We also continue the same files in a new
conversation, to see what the old one adds.

In two studies, the new message objects to work that is correct. In {{rw.cave.tasks}} of the {{rw.cave.all}} tasks of
[CAVE](#ref-cave), an agent is blamed for something that it has built itself, once in the same session and once in a new
one. In [a study of Claude Code](#ref-pushback), the agent repairs a small Python module, and copies of this session
then get different objections, all of them unfounded. (Both studies also have controls in which the objection is right.
Our diagnosis fork has none.) Where it had neither tests nor a rule to check such claims first, the agent broke its own
repair after {{rw.pushback.broke}} of them. Of all the studies that we found, this one is closest to our method. For two
of its models, it also sends two of the messages to the same state again. In {{rw.pushback.same}} of these
{{rw.pushback.pairs}} pairs, both copies kept the repair or both broke it. But its messages object to the work, and none
of them repeats a rule.

The experiment that is closest to our reminder fork is not about code. In [Lost in Context
Compaction](#ref-context_compaction), an agent that works in a mailbox has been told not to act without approval. Then a
summary replaces the conversation and mostly loses this instruction, and each saved state is continued with and without
it in the user's next message. With it, the agent deleted mails without approval in {{rw.compaction.with}} instead of
{{rw.compaction.without}} of {{rw.compaction.sessions}} sessions. So this sentence mostly gives back a rule that was
lost, while our agents can still read the rule in the conversation. And no state gets the same message a second time,
which would show how much two runs differ by chance. The study also puts lost instructions back into
{{rw.compaction.coding}} recorded coding sessions, but there it only asks a multiple-choice question.

Other forks repeat, add or change something, too. In [OPRD](#ref-oprd), the harness reminds the agent. In whole runs,
this raised the share of solved tasks by up to {{rw.oprd.gain}} points on average, but the two answers to the same step,
with and without the reminder, are not compared. [Replace or Append?](#ref-replace_or_append) asks how a harness should
store an instruction that has been replaced, and one of its variants repeats the current one before every step.
[ContextEcho](#ref-contextecho) repeats the goal, adds a placebo or adds nothing, but measures the tone and the form of
the answers and not the code. [Continuation Audits](#ref-continuation_audits) adds a rule in a file, but runs no code.
Outside of work on software, [DIVERT](#ref-divert) and [InterventionBench](#ref-interventionbench) change the user's
message, and [Recovery or Repetition?](#ref-recovery_or_repetition) repeats a rule.

**Chance.** The same state does not always lead to the same work. Two studies measure this with identical copies of one
state, but they compare models and not messages. In [Replay Gap](#ref-replay_gap), between {{rw.replay.low}} and
{{rw.replay.high}} of the copies of a coding agent took other actions than the original, depending on the setting. But
none of {{rw.replay.copies}} copies solved a task that the original had failed, or the other way round. (At most
{{rw.replay.solved}} of these tasks were solved at all.) In the coding tasks of [IMPACT](#ref-impact),
{{rw.impact.solved}} of the copies solved the task, and at {{rw.impact.mixed}} of {{rw.impact.points}} states some did
and others did not. [Two](#ref-same_next_action) [more studies](#ref-which_repairs) continue a state once unchanged and
once with a change, such as another output of a tool or another file to read, and [another one](#ref-failed_edit_plan)
has published plans to do so. (The second of them also adds a sentence such as "Do not use undo" before the last step,
but this repeats no rule of a user.) In [a study of Gemma 4 31B](#ref-one_run), one of our main models but there in a
compressed version, even two complete runs without any change ended differently in {{rw.onerun.changed}} of
{{rw.onerun.tasks}} tasks. So every study has to measure anew how much chance moves a grade.

**Rules that users state.** It is known that a reminder can help, but it does not always. In one study, whose rules file
described another project, [a single further sentence in the prompt](#ref-in_context_not_followed) lowered the number of
sessions that left out a rule from seven of {{rw.context.sessions}} to none. With a corrected file, no session left it
out even without the sentence. With a plain prompt, [a sentence that points to a visible rule](#ref-one_ticket_sentence)
raised the passes from {{rw.ticket.before}} to {{rw.ticket.after}} of {{rw.ticket.runs}} runs. With a more careful
prompt, there were {{rw.ticket.careful_after}} instead of {{rw.ticket.careful_before}}. In [prepared coding
sessions](#ref-false_handback), a user had once permitted a kind of step. With a note in the last request that records
this as a standing permission, one model did {{rw.handback.with}} of {{rw.handback.runs}} such steps instead of
{{rw.handback.without}}, and three others did {{rw.handback.others_with}} instead of {{rw.handback.others_without}}. In
the study of Gemma 4 31B, the harness put the agent's last finding back in front of it, and {{rw.onerun.with}} instead
of {{rw.onerun.without}} of {{rw.onerun.all}} tasks were solved. In all of these studies each run begins anew or with a
session that was written in advance. We ask what one sentence changes in the middle of a conversation that our main
models have led themselves.

A rule can also hold without a reminder. In [one study](#ref-working_set), a document states {{rw.workingset.rules}}
rules for the code once, and up to {{rw.workingset.tasks}} unrelated tasks follow, one at a time. In all seven trials,
the agent kept every rule in every task and did not read the document again. To find out more, its authors propose to
"fork the same pre-edit state" and to give a fact that is needed there not at all, early, late or once more. Our
reminder fork is a small test of this kind.

Two other things can look like the effect of a reminder. The first is [the place of a rule](#ref-owner_rules). In one
study, a model broke a rule in {{rw.owner.far}} of the runs when it stood far from the task, and in {{rw.owner.near}}
when it stood right before it. Our reminder also brings the rule close to the new request. So our fork cannot tell
whether it helps to hear a rule again or to have it near. The second is the harm that neutral words can do. In
[Intent-Eval](#ref-intent_eval), two extra turns that change nothing cost {{rw.intent.neutral}} points on average, but
on code they cost a Gemini model {{rw.intent.code_gemini}} points and Gemma 4 26B, one of our main models,
{{rw.intent.code_gemma}}. (They can also help. In [another study](#ref-budget_placebo), whose agents had a token limit
that nobody told them about, an unrelated sentence in the instructions raised the share of solved tasks by
{{rw.budget.neutral}} points.) Our branch without a reminder has neutral words in its place. What these do by themselves
stays unknown.

An agent that follows a rule has not necessarily taken it from the conversation. [TellOnce](#ref-tellonce) turns
corrections into rules for later tasks, and agents that had never seen these rules still met {{rw.tellonce.unseen}} of
them. In an early version of a task of [canon-bench](#ref-canon_bench), an agent passed every check on a rule from an
earlier session, because it had read the rule off the files which that session had left. This is another reason for our
branch with a new conversation.

**Users who are wrong.** In [SWE-Touch](#ref-swe_touch), a user who edits the code in a wrong direction costs nine
models {{rw.touch.code}} points on average. A message announces the edit. Four of them also got only the message,
without the edit. This changed the score by only {{rw.touch.message_low}} to {{rw.touch.message_high}} points. In
[XYEval](#ref-xyeval), a wrong direction in the issue lowered the number of solved tasks by {{rw.xyeval.low}} to
{{rw.xyeval.high}} for five models on one of its benchmarks. On a second one, four of them lost as well, and one solved
slightly more tasks. [TPR-Bench](#ref-tpr_bench) gives an agent the same claim of a user in two versions of a
repository, false in one and true in the other. [Thinking-in-Bets](#ref-thinking_in_bets) is a method against giving in
to such users. Without it, five Gemini models took back some correct verdicts on finished code after a complaint without
evidence. We test three of these models as well.

**Fair and safe grading.** [RealCodeBench](#ref-realcodebench) grades a requirement only after the user has stated it,
as we do. [PersonaCodeBench](#ref-personacodebench) records which requirements the user did not disclose and does not
blame the agent for them, but its main result counts such a run as not passed. Before version {{rw.harbor.fixed}} of the
[Harbor](#ref-harbor_packages) framework, tasks with several steps could leave the tests of one step readable in the
next one, if the tests ran in the agent's own container. In the first evaluation of EvoCode-Bench (now EvoDev-Bench),
agents [read or ran them](#ref-evodev_card) in {{rw.evocode.leaked}} of {{rw.evocode.tasks}} tasks, as its authors
reported before they ran everything again. [Researchers in Berkeley](#ref-rdi_benchmarks_cont) got almost full scores on
several benchmarks without solving the tasks. [SplitBench](#ref-splitbench) already keeps expected values out of the
reach of the agent, [MirrorCode](#ref-mirrorcode) grades outside of the agent's container, and [another
work](#ref-signed_rl_environments) tests its graders with solutions that cheat. We combine these measures.

**What is different here.** We found no earlier coding study that saves the repository and the conversation of a model's
own session, continues this state with and without one sentence that repeats a rule the user had stated, and also with
the identical message again, to measure chance. The two closest ones, the study of Claude Code and the experiment with
the mailbox, lack parts of this, as said above. Our statement is about the reminder fork together with the repeat, and
only about the models that played the first three turns themselves.

We also found no coding benchmark in which every task states a standing rule with a scope, later adds an exception for
one scope, and reports the two sides as a measure of its own: does the exception hold in its place, and the rule
everywhere else? Four works that we could read in full come near. In GameEvoBench, some of the changes have a scope, and
both sides of them are tested. Its results show changed, revoked and kept requirements apart, but not those of the
changes with a scope. In every task of [SWE-Unship](#ref-swe_unship), the user takes back something that the agent has
built, in some of them in one place only, which is much like an exception. Separate tests check that it is gone and that
the rest still works. But the tasks are not built around a rule that stays in force elsewhere. In
[DreamBench-SWE](#ref-dreambench_swe), only six tasks check a rule inside and outside of its scope. In [Rewriting the
Past](#ref-rewriting_past), an agent puts dated changes of benefit rules into real software, and the months before and
after the date are counted apart. But the old rules are in the code, and no user has stated them. Outside of coding,
[PACT](#ref-pact) already measures whether a model applies a rule only where it holds, and
[HABIT-Bench](#ref-habit_bench) asks for a habit and for its exception in separate questions.

Both statements rest on two searches by AI agents, which ended on January 1, 2027. The wider one loaded the titles and
abstracts of {{search.works}} works from four open databases. A program chose {{search.abstracts}} abstracts and
{{search.titles}} titles by their words, and AI agents read these. They named {{search.flagged}} works that could be
close, and the references of these led us to {{search.cited}} more. We stopped when every work on code that came up
there three times had been read. Other AI agents compared all {{search.compared}} works with both statements,
{{search.full}} of them in their full text. The list is in `results/literature/search.json`. We have seen the code of
few of these works, and other languages, company reports and the last days of 2026 are thinly covered. So both
statements can be wrong.

**Table @related@.** A comparison with {{rw.works}} of the closest benchmarks, as they describe themselves. "No" means that we found nothing of the kind in the full text. Most works that continue a saved conversation in more than one way are named in the text above and not in this table. *One user variable at a time* says what differs between two runs that are compared, and a semicolon separates different comparisons. *Unstated rules* says what a benchmark does so that no agent is blamed for something that the user never said. "Audited before the runs" means that people or a model looked for such demands in the tests beforehand. "Left unsaid if already met" means that a request is dropped if the code already meets it.

<!-- begin table related -->
<!-- end -->
