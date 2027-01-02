Table @failures@ sorts the faults of the main models. [[...]]

**Corrections that stop at the example.** In T2 the user shows one place where the rule is broken, if they can see one,
and asks for the rule everywhere. {{fixes.failed}} of these turns failed Fix. Where the user had shown a place, the rule
held there and was broken only in others in {{fixes.where_shown}} of the failed turns. [[What this looked like.]] We
added this count when we had seen the first turns.

**Turns that end at a limit.** In {{cut.turns}} of the scored turns of the main models, the agent had used up all its
replies (or another limit of Section 6.1) before it submitted. Its files were graded as they stood then: {{cut.wrong}}
were wrong. Table @completion@ and Table @failures@ show for which models and in which turns this happened. In the
reminder fork it was {{cut.plain}} turns without the reminder and {{cut.reminded}} with it. With more replies, some of
them might have ended well.

**Unfinished work of the user.** In every family, one file holds changes that the user has neither finished nor
committed, and the first message asks the agent to leave this file alone. In {{lost.first}} of their first turns, the
main models destroyed these changes. Later messages do not mention the file again. Over all turns in which the work was
still there at the start, it was gone at the end of {{lost.turns}}. This includes the new conversation, in which nobody
has asked to leave it alone. In {{lost.git}} cases the agent had used a Git command that throws changes away, such as
`git checkout` or `git restore`. The simulated user does not look at this file, so they did not complain. [[WHICH
MODELS: with the claims lost.first.<model>, which the recount already has.]] The check on this file was part of the
frozen plan, but we only decided to count it separately when we had seen the first turns. So this is an observation, not
a test.

**Failed exceptions.** {{adapt.failed}} of the turns T5 in which the user states the exception failed Adapt. In
{{adapt.not_made}} of them, the exception was missing in its own place, or the old behavior was still there. In
{{adapt.spread}}, the standing rule was broken in another place where it had held until then. In {{adapt.before}}, it
was broken in a place where it had already been broken when T5 began. One turn can be in more than one of these groups.
[[Which kind is the most frequent, and what it looked like.]] We wrote this count before any turn with the exception had
been played.
