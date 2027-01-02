## 9. From {{suite.families}} Families to 10,000

What would it take to grow? Appendix G answers with straight lines through what we measured, and with assumptions where
we measured nothing (Table @scaling@). Our agents would write {{t.scaling.3.1}} families in about {{t.scaling.3.2}}
days. People would review them in {{t.scaling.3.3}} hours, if one family takes half an hour for a person. One model that
plays six turns of every family once would need {{t.scaling.3.6}} days of the free tier. (This is for Gemini 3.1
Flash-Lite, and without the sharing of T1 to T3 it would need {{t.scaling.3.7}}.) One machine would grade these turns in
{{t.scaling.3.4}} hours. So review by people and requests per day are the bottlenecks, and not grading or storage.

![Cost and gain of more task families](figures/scaling.png)

**Figure @scaling@.** What more families cost and what they buy, if Gemini 3.1 Flash-Lite plays every family once. On the left, the days that the free tier needs, with one shared past for both paths and with separate runs. On the right, the smallest difference that the primary test would find in 80% of cases. All axes are logarithmic.

**Each further family buys less.** Cost and gain do not grow at the same pace (Figure @scaling@). The days rise in step
with the number of families. But the smallest difference that such a run could find at best falls only from
{{t.scaling.1.9}} points with {{t.scaling.1.1}} families to {{t.scaling.3.9}} with {{t.scaling.3.1}} and
{{t.scaling.5.9}} with {{t.scaling.5.1}}.

**Real conversations are no shortcut.** Of {{funnel.total}} conversations, only about {{scale.candidates}} (95% interval
{{scale.candidates_low}} to {{scale.candidates_high}}) meet the conditions on code and license and have, as far as the
patterns of Section 5.1 can tell, a correction, a rule and later work. Many of these marks are wrong, and we do not know
how many of these repositories could be rebuilt.

**Leaks.** In every family, the file with the hidden probes carries a marker string. It can show later whether a model
has learned from the repository. But a larger suite should also keep a part of its families unpublished.
