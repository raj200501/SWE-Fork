**The reminder.** This is the primary comparison (Figure @forks@ and Table @forks@). The new feature followed the rule
in {{h1.first}} of the turns without the reminder and in {{h1.second}} of those with it, if every family counts the
same. The difference is {{h1.lift}} points (95% interval {{h1.ci}}). It rests on {{h1.pairs}} pairs from {{h1.families}}
families. In {{h1.gained}} of them the rule was followed only with the reminder, in {{h1.lost}} only without it
({{h1.p}}). [[SIGNIFICANT, UP: So H1 is supported in these families: the reminder changes what the agents build. |
SIGNIFICANT, DOWN: So the reminder did harm in these families, and H1 is not supported. | NOT SIGNIFICANT: So we did not find an effect. The smallest difference that this test finds in 80% of simulated experiments is {{power.reminder}} points, so a smaller effect may exist.]] [[IF SIGNIFICANT: The test over whole families gives {{h1.p_family}}, so we also expect /
do not claim the effect in other families of this kind. | ELSE: The test over whole families gives {{h1.p_family}}.]] In
some pairs the rule was already broken somewhere when T4 began. Without them, {{h1.held.pairs}} pairs remain, and the
difference is {{h1.held.lift}} points ({{h1.held.p}}).

**The noise.** In {{placebo.disagree}} pairs, two runs with the identical message ended differently. In the reminder
fork it was {{h1.disagree}}. The average difference between the two copies is {{placebo.lift}} points ({{placebo.ci}}).
[[...]]

**The conversation.** With the same files but without the conversation, the rule was followed in {{history.first}} of
the turns, and in {{history.second}} if the agent knew the conversation. The difference is {{history.lift}} points (95%
interval {{history.ci}}, {{history.holm}} after Holm's correction). [[SIGNIFICANT, UP: So in these families agents take
the rule from what was said, and not only from the files. | NOT SIGNIFICANT: So we did not find an effect of the
conversation. In {{history.first}} of the turns the files alone were enough. They hold the code that the agent wrote
when it knew the rule.]]

**The order.** When the user stated the exception one turn after the feature, {{adaptation.first}} of the turns handled
it correctly. When they stated it together with the feature, it was {{adaptation.second}}. The difference is
{{adaptation.lift}} points (95% interval {{adaptation.ci}}, {{adaptation.holm}} after the correction). [[...]]

**The diagnosis.** The bug was gone in {{premise.first}} of the turns without an explanation, and in {{premise.second}}
of those with a wrong one: a difference of {{premise.lift}} points (95% interval {{premise.ci}}, {{premise.holm}} after
the correction). [[...]] The agents changed the blamed file in {{premise.blamed.second}} of the turns with the wrong
explanation and in {{premise.blamed.first}} of the others. They broke something else in {{premise.broken.second}} and
{{premise.broken.first}}. These last numbers only describe the data. [[...]]
