Users of a coding agent do not say everything at once. They correct a result. Some also state a rule that should hold
from now on, ask for more, and later make an exception. If the agent then breaks the rule in a new feature, a comparison
of whole conversations cannot tell why, because they differ in too many ways. SWE-Fork plays {{suite.families}} Python
tasks, written by AI agents, as conversations of five turns. After three turns it saves all files and the conversation,
and continues this state in several branches that differ in one property of what the user says. We measure whether an
agent applies a correction everywhere (Fix), keeps what worked (Keep), carries the rule to a new feature (Reuse) and
limits an exception to its place (Adapt). The list of expected values never enters a container, and an agent is graded
only on what the repository did before and on rules that it was told and that are still in force. Scripted agents with
known behavior were graded as expected in {{controls.as_declared}} turns. A grader that runs the final tests after every
turn would have rejected {{controls.final_only.rejected}} of their correct turns, because it demands features that
nobody has asked for yet.

In an experiment that was planned before its first request, four free models played {{h1.pairs}} pairs of branches with
and without a reminder of the rule. With the reminder, the new feature followed the rule in {{h1.second}} of the turns,
without it in {{h1.first}}: a difference of {{h1.lift}} points ({{h1.p}}; 95% interval, for other tasks of this kind,
{{h1.ci}}). [[SIGNIFICANT, UP: So the reminder helped in these families. | SIGNIFICANT, DOWN: So the reminder did harm
in these families. | NOT SIGNIFICANT: So we did not find an effect of the reminder. Even at best, the test would often
miss a difference below about {{power.reminder}} points.]] [[ONLY IF BOTH TESTS ARE SIGNIFICANT: We expect the same in
other families of this kind.]] [[DESCRIPTIONS, each for single models and not for all together, e.g. how often a
correction was applied everywhere; and how many turns that the simulated user approved were wrong.]] We also looked at
the metadata of {{funnel.total}} public conversations with coding agents and at the words of a random sample. People
often correct an agent, but as far as simple patterns can tell, conversations with all parts of such a task are rare.
Code, tasks and all raw results are public.
