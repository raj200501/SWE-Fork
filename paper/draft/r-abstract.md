Users of a coding agent do not say everything at once. They correct a result, state a rule that should hold from now on,
ask for more, and later make an exception. If the agent then breaks the rule in a new feature, a comparison of whole
conversations cannot tell why, because they differ in many ways. SWE-Fork saves the files and the conversation after
three turns, and continues this state in branches that differ in one property of what the user says. Its
{{suite.families}} Python tasks, written by AI agents, measure whether an agent applies a correction everywhere (Fix),
keeps what worked (Keep), carries the rule to a new feature (Reuse) and limits an exception to its place (Adapt). An
agent is graded only on what the repository did before and on rules that it was told and that are still in force.
Scripted agents with known behavior were graded as expected in {{controls.as_declared}} turns. A grader that runs the
final tests after every turn would have rejected {{controls.final_only.rejected}} of their correct turns.

In an experiment planned before its first request, four free models played {{h1.pairs}} pairs of branches with and
without a reminder of the rule. The new feature followed the rule in {{h1.second}} of the turns with the reminder and in
{{h1.first}} without it: a difference of {{h1.lift}} points ({{h1.p}}; 95% interval, for other tasks of this kind,
{{h1.ci}}). [[effect h1 = up: So the reminder helped in these families. | down: So the reminder did harm in these
families. | none: So we did not find an effect. Even at best, the test would often miss a difference below about
{{power.reminder}} points.]] [[others h1 = both: We expect the same in other families of this kind. | here: Whether
other families would show this stays open. | family: | none:]] [[DESCRIPTIONS, each for single models and not for all
together, e.g. how often a correction was applied everywhere; how many turns that the simulated user approved were
wrong; how often one model threw away unfinished work of the user.]] We also searched the metadata of {{funnel.total}}
public conversations with coding agents and the words of a random sample. As far as simple patterns can tell, those with
all parts of such a task are rare. Code, tasks and all raw results are public.
