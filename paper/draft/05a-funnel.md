### 5.1 What Real Conversations Contain

How often do real conversations contain the parts of such a task? We looked into two public collections.
[AgentLogs](#ref-agentlogs) holds {{funnel.total}} conversations with a cloud agent. *DataClaw* is a tool with which
volunteers [upload](#ref-dataclaw) sessions of their terminal agents. Regular expressions, our *patterns*, marked what
people do in their later messages. Then AI agents that did not know the marks judged some of these messages. Appendix F
has the method, all counts and this audit. The people in AgentLogs did not opt in, so we publish counts and the ids of
the judged messages, but no names and none of their words.

**People do state lasting rules.** Our random sample of AgentLogs has {{funnel.sample}} conversations. Of these,
{{funnel.talks}} are in English and have later messages. In {{t.prevalence.1.2}} of them a later message is marked as a
correction, in {{t.prevalence.2.2}} one as a standing rule, and in {{t.prevalence.3.2}} one as an exception. The marks
are often wrong. The AI agents confirmed {{t.prevalence.1.4}} marked corrections, {{t.prevalence.2.4}} rules and
{{t.prevalence.3.4}} exceptions, and among unmarked messages they found {{t.prevalence.1.5}}, {{t.prevalence.2.5}} and
{{t.prevalence.3.5}}. Later work that falls under a rule exists, too. To see this, they read {{audit.rules}} whole
conversations with a marked rule. Where they confirmed the rule, they found such work in {{audit.reuse_agentlogs}}
conversations of AgentLogs and in {{audit.reuse_dataclaw}} of DataClaw.

**The whole pattern seems to be rare.** Two questions must be kept apart. *How often do all parts occur at all?* We
looked for a correction, a standing rule, new work, and then an exception or a change of mind, in this order. The
patterns find all of it in {{funnel.pattern}} English conversations of the AgentLogs sample, and in {{dataclaw.pattern}}
in DataClaw. *How many conversations could become a task?* For this, the state of the code must be known as well, and in
AgentLogs the license must be permissive. Figure @funnel@ shows what remains after each such *filter*. In the end it is
{{funnel.sample_all}} conversations of the sample, which corresponds to about {{funnel.estimate}} in all of AgentLogs
(95% interval {{funnel.estimate_low}} to {{funnel.estimate_high}}, for the chance in drawing the sample only), and
{{dataclaw.all_gates}} sessions of DataClaw. The true numbers can lie well outside of such an interval: wrong marks make
our counts too high, and missed messages make them too low. We also made the order stricter after we had seen a first
count (Appendix F).

![Conversations that remain after each filter](figures/funnel.png)

**Figure @funnel@.** How many conversations of AgentLogs remain after each filter. A conversation is a row of *sessions*, and each session is one run of the agent. Above, all conversations and their metadata. Below, those of a random sample that pass all filters above, judged by patterns in what people wrote. Every conversation is counted at the first filter that it fails.

So the situation of T4 is real: people state lasting rules, and later work can fall under them. Whether they then make
an exception to such a rule, as in T5, we did not check. AI agents wrote our tasks for this purpose, and none of them is
taken from a real conversation. We had decided this before we had these counts.
