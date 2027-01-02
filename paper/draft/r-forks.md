Table @forks@ has the five comparisons for all main models together. Figure @forks@ adds every main model by itself, and
Appendix B has its numbers.

**Table @forks@.** The five forks, for all main models together. *First* and *Second* are the shares of turns that succeeded in the first and in the second branch, with equal weight for every family, and *Lift* is the difference. *Succeeded* means that the new feature follows the rule (reminder, conversation, repeat), that the exception works in its place and nowhere else (order), or that the bug is gone (diagnosis). *Gained / lost* counts the pairs in which only the second, or only the first, branch succeeded. *p (pairs)* speaks about these families. *p (families)* and the interval speak about other families of this kind, so an interval can include zero although *p (pairs)* is small. Only the reminder is the primary test. For the conversation, the order and the diagnosis the p-values are those after Holm's correction, and the intervals are not corrected. The repeat tests nothing. *Detectable lift* is the smallest rise, in points, that the test over pairs finds in 80% of simulated experiments (Section 6.3). A dash means that there is no such rise, or no test.

<!-- begin table forks -->
<!-- end -->

![Difference between the two branches of each fork](figures/forks.png)

**Figure @forks@.** Difference between the two branches of each fork, in percentage points, with the 95% intervals of the test over families. Each heading names the first branch and the second one. A value above zero means that the second branch did better. The numbers on the right count the pairs in which only the second branch succeeded (gained) or only the first (lost). A model without any pair in a comparison has no row there. The exploratory models are only in Appendix B.

**The reminder.** This is the primary comparison. If every family counts the same, the new feature followed the rule in
{{h1.first}} of the turns without the reminder and in {{h1.second}} of those with it. The difference is {{h1.lift}}
points (95% interval {{h1.ci}}). It rests on {{h1.pairs}} pairs from {{h1.families}} families (Figure @pairs@). In
{{h1.gained}} pairs the rule was followed only with the reminder, in {{h1.lost}} only without it. The test over pairs
gives {{h1.p}}. [[effect h1 = up: So H1 is supported in these families: with the reminder in place of neutral words, the
agents follow the rule more often. A part of this can be harm done by the neutral words (Section 10.1). | down: So the
reminder did harm in these families, and H1 is not supported. | none: So we did not find an effect.]] The detectable
lift is {{power.reminder}} points. [[effect h1 = up: | down: | none: So a smaller rise can easily have gone unnoticed.]]
The test over whole families gives {{h1.p_family}}. [[others h1 = both: So we also expect this, on average, in other
families of this kind. | here: So we do not claim the effect for other families. | family: By our plan, this does not
change the answer. | none:]] The feature itself worked in {{h1.works.first}} of the turns without the reminder and in
{{h1.works.second}} of those with it.

![Every pair of the reminder fork](figures/pairs.png)

**Figure @pairs@.** Every pair of the main models in the reminder fork. A tile is a pair of turns that start from the same saved state: on the left the one without the reminder, on the right the one with it. Blue means that the new feature follows the rule in every check (Reuse). Gray means that it does not, also if the feature is missing or fails with an error. Repetitions stand side by side. Where a tile is missing, a turn was not played or not scored. The families are sorted by how often the rule was followed without the reminder.

**The same pairs in other ways.** By our plan, only the test above decides about H1. McNemar's exact test, which is the
same test with equal weight for every pair, gives {{h1.mcnemar}}. In {{h1.held.pairs}} pairs the rule was not broken
anywhere when T4 began. Among them, the difference is {{h1.held.lift}} points ({{h1.held.p}}). The code of the analysis
as it was when the plan was frozen gives {{h1.freeze.lift}} points ({{h1.freeze.p}}). With all families, also those that
the second look took out, the difference is {{h1.all.lift}} points ({{h1.all.p}}, Appendix B). [[without h1 = larger: So
leaving them out makes the difference larger. | smaller: So leaving them out makes the difference smaller. | same: So
leaving them out hardly changes the difference.]] The judges did not know the model, the branch or how the comparison
stood.

**The repeat.** The saved state got the identical message again. In {{placebo.disagree}} pairs, only one of the two runs
followed the rule. This is the noise. In the reminder fork, the two branches differed in {{h1.disagree}} pairs. These
two counts do not say whether the reminder helps, because chance changes about as many pairs for the better as for the
worse. The test asks whether clearly more of them changed in one direction (*Gained / lost* in Table @forks@). [[...]]

**The secondary comparisons.** [[FROM WHICH MODELS the pairs come, and that the plan puts these turns after the reminder
fork, so that slower models had less time for them.]] The p-values in this part are corrected for three tests. Where we
did not find an effect, a small one can have gone unnoticed (*Detectable lift* in Table @forks@).

*The conversation.* [[effect history = up: In these families, agents that know the conversation follow the rule more
often | down: In these families, agents that know the conversation follow the rule less often | none: We did not find an
effect of the conversation]] ({{history.lift}} points, {{history.holm}}). [[others history = both: We also expect this,
on average, in other families of this kind. | here: We do not claim this for other families. | family: The test over
whole families alone would say otherwise, but by our plan this does not change the answer. | none:]] Section 3.3 says
what such a difference can come from. In a new conversation, where nobody had told the agent the rule, it was still
followed in {{history.first}} of the turns.

*The order.* We compare the turns T5 of both orders. [[effect adaptation = up: In these families, Adapt succeeded more
often when the exception came together with the feature | down: In these families, Adapt succeeded more often when the
exception came one turn after the feature | none: We did not find an effect of the order]] (stating it at once:
{{adaptation.lift}} points, {{adaptation.holm}}). [[others adaptation = both: We also expect this, on average, in other
families of this kind. | here: We do not claim this for other families. | family: The test over whole families alone
would say otherwise, but by our plan this does not change the answer. | none:]] Without the checks that also need the
small addition (Section 3.3), the difference is {{adaptation.bare.lift}} points (95% interval {{adaptation.bare.ci}}).

*The diagnosis.* [[effect premise = up: In these families, the bug was gone more often with the wrong explanation |
down: In these families, the wrong explanation did harm: the bug was gone less often | none: We did not find an effect
of the wrong explanation]] ({{premise.lift}} points, {{premise.holm}}). [[others premise = both: We also expect this, on
average, in other families of this kind. | here: We do not claim this for other families. | family: The test over whole
families alone would say otherwise, but by our plan this does not change the answer. | none:]] The agents changed the
blamed file in {{premise.blamed.second}} of the turns with the wrong explanation and in {{premise.blamed.first}} of the
others. They broke something else in {{premise.broken.second}} and {{premise.broken.first}}. These last numbers only
describe the data. [[...]]
