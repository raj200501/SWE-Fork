**The reminder.** This is the primary comparison. Figure @pairs@ shows every single pair, and Figure @forks@ and Table
@forks@ show the averages. The new feature followed the rule in {{h1.first}} of the turns without the reminder and in
{{h1.second}} of those with it, if every family counts the same. The feature itself worked in {{h1.works.first}} and
{{h1.works.second}} of these turns. (All shares in this section have these weights, and come from the same pairs as the
difference next to them.) The difference is {{h1.lift}} points (95% interval {{h1.ci}}). It rests on {{h1.pairs}} pairs
from {{h1.families}} families. In {{h1.gained}} pairs the rule was followed only with the reminder, in {{h1.lost}} only
without it. The test over pairs gives {{h1.p}}. [[effect h1 = up: So H1 is supported in these families: the reminder
changes what the agents build. | down: So the reminder did harm in these families, and H1 is not supported. | none: So
we did not find an effect.]] The smallest difference that this test finds in 80% of simulated experiments is
{{power.reminder}} points. [[effect h1 = up: | down: | none: So an effect of this size or less can have gone
unnoticed.]] The test over whole families gives {{h1.p_family}}. [[others h1 = both: So we also expect the effect in
other families of this kind. | here: So we do not claim the effect for other families. | family: By our plan, this does
not change the answer. | none:]]

![Every pair of the reminder fork](figures/pairs.png)

**Figure @pairs@.** Every pair of the main models in the reminder fork. A tile is a pair of turns that start from the same saved state: on the left the one without the reminder, on the right the one with it. Blue means that the new feature follows the rule in every check (Reuse). Gray means that it does not, also if the feature is missing or fails with an error. Repetitions stand side by side. Where a tile is missing, a turn was not played or not scored. The families are sorted by how often the rule was followed without the reminder.

**The same pairs in other ways.** By our plan, only the test above decides about H1. McNemar's exact test, which is the
same test with equal weight for every pair, gives {{h1.mcnemar}}. In some pairs the rule was already broken somewhere
when T4 began. Without them, {{h1.held.pairs}} pairs remain, and the difference is {{h1.held.lift}} points
({{h1.held.p}}). The code of the analysis as it was when the plan was frozen gives {{h1.freeze.lift}} points
({{h1.freeze.p}}). With all families, also the one that the second look took out, the difference is {{h1.all.lift}}
points ({{h1.all.p}}, Appendix B). [[without h1 = larger: So leaving this family out makes the difference larger. |
smaller: So leaving this family out makes the difference smaller. | same: So leaving this family out hardly changes the
difference.]] The judges who took it out did not know the model, the branch or how the comparison stood.

**The noise.** In {{placebo.disagree}} pairs, only one of two runs with the identical message followed the rule in the
new feature. In the reminder fork it was {{h1.disagree}}. The average difference between the two copies is
{{placebo.lift}} points (95% interval {{placebo.ci}}). [[...]]

**The secondary comparisons.** They rest on {{history.pairs}} pairs for the conversation, {{adaptation.pairs}} for the
order and {{premise.pairs}} for the diagnosis. [[FROM WHICH MODELS, and that the plan puts these turns after the
reminder fork, so that slower models had less time for them.]] Their p-values are corrected for three tests.

**The conversation.** With the same files but without the conversation, the rule was followed in {{history.first}} of
the turns, and in {{history.second}} if the agent knew the conversation. The difference is {{history.lift}} points (95%
interval {{history.ci}}, {{history.holm}} after Holm's correction). [[effect history = up: So in these families agents
that know the conversation follow the rule more often. This can come from the rule itself or from everything else in the
conversation. | down: So the conversation did harm in these families: agents that knew it followed the rule less often.
| none: So we did not find an effect of the conversation.]] The test over whole families gives {{history.holm_family}}
after the correction. [[others history = both: So we also expect this in other families of this kind. | here: So we do
not claim this for other families. | family: By our plan, this does not change the answer. | none:]] In
{{history.first}} of the turns the agent followed the rule although nobody had told it. It can have taken it from the
files, which hold the code written when the rule was known, or it would have done so anyway.

**The order.** We compare the turns T5 of both orders. When the user stated the exception one turn after the feature,
{{adaptation.first}} of them handled it correctly. When they had stated it together with the feature, in T4, it was
{{adaptation.second}}. The difference is {{adaptation.lift}} points (95% interval {{adaptation.ci}}, {{adaptation.holm}}
after the correction). Without the checks that also need the small addition (Section 3.3), it is
{{adaptation.bare.lift}} points ({{adaptation.bare.ci}}). [[effect adaptation = up: So in these families the exception
was handled better when it came together with the feature. | down: So in these families it was handled better when it
came one turn later. | none: So we did not find an effect of the order.]] The test over whole families gives
{{adaptation.holm_family}} after the correction. [[others adaptation = both: So we also expect this in other families of
this kind. | here: So we do not claim this for other families. | family: By our plan, this does not change the answer. |
none:]]

**The diagnosis.** The bug was gone in {{premise.first}} of the turns without an explanation, and in {{premise.second}}
of those with a wrong one: a difference of {{premise.lift}} points (95% interval {{premise.ci}}, {{premise.holm}} after
the correction). [[effect premise = down: So the wrong explanation did harm in these families. | up: So in these
families the bug was gone more often with the wrong explanation. | none: So we did not find an effect of the wrong
explanation.]] The test over whole families gives {{premise.holm_family}} after the correction. [[others premise = both:
So we also expect this in other families of this kind. | here: So we do not claim this for other families. | family: By
our plan, this does not change the answer. | none:]] The agents changed the blamed file in {{premise.blamed.second}} of
the turns with the wrong explanation and in {{premise.blamed.first}} of the others. They broke something else in
{{premise.broken.second}} and {{premise.broken.first}}. These last numbers only describe the data. [[...]]
