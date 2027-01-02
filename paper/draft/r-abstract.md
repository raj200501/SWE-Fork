Users of a coding agent correct a result, state a rule that should hold from now on, ask for more, and later make an
exception. If the agent then breaks the rule in a new feature, a comparison of whole conversations cannot show what
mattered, because they differ in many things at once. SWE-Fork saves the files and the conversation after three turns
and continues this state in branches that differ in one property of what the user says. Its {{suite.families}} small
Python tasks measure whether an agent applies a correction everywhere (Fix), keeps what worked (Keep), carries the rule
to a new feature (Reuse) and makes an exception in one place only (Adapt). AI agents wrote the tasks; none comes from a
real conversation, and no person has solved one. An agent is graded only on what the repository did before and on what
it was told. In {{controls.as_declared}} turns of scripted agents the grade was as declared, and the checks noticed
{{mutation.noticed}} of small changes to correct solutions. In an experiment planned before its first request, four free
models from one company played {{h1.pairs}} pairs of branches in {{h1.families}} of the tasks: in one the user repeats
the rule for the new feature, in the other neutral words take its place. If every task counts the same, the new feature
followed the rule in {{h1.second}} of the turns with the reminder and in {{h1.first}} without it: {{h1.lift}} points
({{h1.p}}; 95% interval, for other tasks of this kind, {{h1.ci}}). [[effect h1 = up: So the reminder helped in these
tasks. | down: So the reminder did harm in these tasks. | none: So we did not find an effect; the test would often miss
a rise below about {{power.reminder}} points.]] [[others h1 = both: We expect this, on average, in other tasks of this
kind, too. | here: Whether other tasks would show this stays open. | family: | none:]] [[DESCRIPTIONS, short, each for
single models and not for all together, e.g. how often a correction was applied everywhere; how many turns that the
simulated user approved were wrong.]] In a random sample of public conversations with a coding agent, simple patterns
find all parts of such a task in only {{funnel.pattern}} English ones. Code, tasks and all raw results are public.
