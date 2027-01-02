Users of a coding agent correct a result, state a rule that should hold from now on, ask for more, and later make an
exception. If the agent then breaks the rule in a new feature, a comparison of whole conversations cannot show which
difference between them mattered, because there are many. SWE-Fork saves the files and the conversation after three
turns, and continues this state in branches that differ in one property of what the user says. Its {{suite.families}}
small Python tasks measure whether an agent applies a correction everywhere (Fix), keeps what worked (Keep), carries the
rule to a new feature (Reuse) and makes an exception in its place and nowhere else (Adapt). AI agents wrote the tasks.
None is taken from a real conversation, and no person has solved one. An agent is graded only on what the repository did
before and on rules that it was told and that are still in force. Scripted agents with known behavior were graded as
expected in {{controls.as_declared}} turns. In an experiment planned before its first request, four free models played
{{h1.pairs}} pairs of branches with and without a reminder of the rule. The new feature followed the rule in
{{h1.second}} of the turns with the reminder and in {{h1.first}} without it: a difference of {{h1.lift}} points
({{h1.p}}; 95% interval, for other tasks of this kind, {{h1.ci}}). [[effect h1 = up: So the reminder helped in these
tasks. | down: So the reminder did harm in these tasks. | none: So we did not find an effect. Even at best, the test
would often miss a difference below about {{power.reminder}} points.]] [[others h1 = both: We expect the same in other
tasks of this kind. | here: Whether other tasks would show this stays open. | family: | none:]] [[DESCRIPTIONS, short,
each for single models and not for all together, e.g. how often a correction was applied everywhere; how many turns that
the simulated user approved were wrong.]] In {{funnel.total}} public conversations with coding agents, as far as simple
patterns can tell, only few contain a correction, a lasting rule, new work, and then an exception or a change of mind.
Code, tasks and all raw results of the experiment are public.
