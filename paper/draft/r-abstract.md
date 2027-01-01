Users of a coding agent do not say everything at once. They correct a result, state a rule that should hold from now on,
ask for more, and later make an exception. If the agent then breaks the rule in a new feature, a comparison of whole
conversations cannot tell why, because they differ in too many ways. SWE-Fork plays {{suite.families}} Python tasks,
written by AI agents, as conversations of five turns. After three turns it saves all files and the conversation, and
continues this state in several branches that differ in one property of what the user says. We measure whether an agent
applies a correction everywhere (Fix), keeps what worked (Keep), carries the rule to a new feature (Reuse) and limits an
exception to its place (Adapt). Expected values never enter a container, and an agent is graded only on what the
repository did before and on rules that it was told and that are still in force. Scripted agents with known behavior
were graded as expected in {{controls.as_declared}} turns. A grader that runs only the final tests would have rejected
{{controls.final_only.rejected}} of their correct turns.

In an experiment that was planned before its first request, four free models played {{h1.pairs}} pairs of branches with
and without a reminder of the rule. [[With the reminder, the new feature followed the rule in {{h1.second}} of the
turns, without it in {{h1.first}}: a difference of {{h1.lift}} points (95% interval {{h1.ci}}, {{h1.p}}). | So we did
not find an effect of the reminder.]] [[DESCRIPTIONS, e.g. how many corrections were applied everywhere; how many turns
that the simulated user approved were wrong.]] We also looked at {{funnel.total}} public conversations with coding
agents. People often correct an agent, but as far as simple patterns can tell, conversations with all parts of such a
task are rare. Code, tasks and all raw results are public.
