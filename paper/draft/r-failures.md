Table @failures@ sorts the faults of the main models. [[...]]

**Corrections that stop at the example.** In T2 the user shows one place where the rule is broken, if it can see one,
and asks for the rule everywhere. {{fixes.failed}} of these turns failed Fix. In {{fixes.where_shown}} of the failed
turns in which the user had shown a place, the rule held there and was broken only in others. [[What this looked like.]]

**Turns that end at a limit.** In {{cut.turns}} of the scored turns of the main models, the agent had used up all its
replies (or another limit of Section 6.1) before it submitted. As the files stood then, {{cut.wrong}} were wrong. (The
new conversation counts here as well. There, a turn is also wrong if it breaks the rule that nobody had told the agent.)
In the reminder fork it was {{cut.plain}} turns without the reminder and {{cut.reminded}} with it. With more replies,
some of them might have ended well.

**Unfinished work of the user.** In every family, one file holds changes that the user has neither finished nor
committed. The first message asks the agent to leave it alone, and later ones do not mention it. The main models
destroyed these changes in {{lost.first}} of their first turns, and in {{lost.turns}} of all turns in which they were
still there at the start. (This includes the new conversation, in which nobody has asked to leave them alone.) In
{{lost.git}} cases the agent had used a Git command that throws changes away, such as `git checkout` or `git restore`.
The simulated user does not look at this file, so it did not complain. [[WHICH MODELS: with the claims
lost.first.<model>, which the recount already has.]]

**Failed exceptions.** {{adapt.failed}} of the turns T5 in which the user states the exception failed Adapt. In
{{adapt.not_made}} of them, the exception was missing in its own place, or the old behavior was still there. In
{{adapt.spread}}, the standing rule was broken in another place where it had held until then, and in {{adapt.before}} in
a place where it had already been broken when T5 began. One turn can be in more than one of these groups. [[Which kind
is the most frequent, and what it looked like.]]
