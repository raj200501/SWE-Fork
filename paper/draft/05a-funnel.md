### 5.1 What Real Conversations Contain

How often do real conversations contain the parts of such a task? We counted in two public collections that anyone may
download. [AgentLogs](#ref-agentlogs) holds {{funnel.total}} conversations with a cloud agent, most of them about one
pull request. People started most of them. Most of the others were started by buttons, schedules and programs. The
people in AgentLogs did not opt in. We read the metadata of all conversations in [its dataset](#ref-agentlogs_card).
Their words are stored in very large logs, so we drew blocks of these logs at random and read the {{funnel.sample}}
conversations that begin in them. *DataClaw* is a tool with which volunteers [upload](#ref-dataclaw) sessions of their
terminal agents. We read {{dataclaw.sessions}} sessions. Copied uploads are left out, and so are sessions that begin
with the same two messages as a longer one. Also left out are the two largest uploads, which hold {{dataclaw.left_out}}
of the bytes of all distinct ones, because they did not fit under our download limit. The repository says what exactly
we counted as a message (`docs/TRACE_FUNNEL.md`).

We sent the conversations through a *funnel*, a row of gates. They have nothing to do with the gates for our own tasks
in Section 5.3. They run in a fixed order, cheap ones first, and every conversation is counted at the first gate that it
fails (Figure @funnel@ and Table @gates@). In AgentLogs, {{funnel.metadata}} conversations ({{funnel.metadata_share}})
pass the gates on metadata. These ask, among other things, whether people started at least two of its sessions, whether
every session was completed, whether the state of the code is known for each of them, and whether the license is a
permissive one. The first three gates on the words ask whether we know them, whether they are the person's own and not
only a button's text or a quote, and whether most of them are English. The other four are patterns, which we wrote as
regular expressions. Together these seven remove almost all of the rest. In the sample, {{funnel.sample_metadata}}
conversations pass the first group of gates. In only {{funnel.sample_all}} of them do the patterns find all parts in
their order: a correction, a standing rule, new work, and an exception or a revision. This corresponds to about
{{funnel.estimate}} conversations in the whole collection (95% interval {{funnel.estimate_low}} to
{{funnel.estimate_high}}). The interval covers only the chance in drawing the sample. In our first count, only the new
work and the exception or revision had to come after the rule. We made the order stricter after we had seen the result.
In the first order, {{funnel.looser}} conversations of the sample pass, which corresponds to about
{{funnel.looser_estimate}}.

The patterns are often wrong, as we show below, and we did not check whether the exception concerns the rule. So the
true number can lie well outside of this interval. Wrong marks make our count too high, and missed messages make it too
low. In DataClaw, the patterns find all parts in {{dataclaw.all_parts}} sessions that change files. Only
{{dataclaw.all_gates}} of them show their repository and their commit, for which the exports have no field. One of these
comes from the projects on which we wrote the patterns.

![Conversations that pass each gate](figures/funnel.png)

**Figure @funnel@.** How many conversations of AgentLogs remain after each gate. Above, all conversations and their metadata. Below, those of a random sample that pass all gates above, judged by patterns in what people wrote.

**Table @gates@.** The gates of Figure @funnel@. *Rejected here* counts every conversation once, at the first gate that it fails. *Fail it at all* counts it at every gate that it fails, and *Fail nothing else* counts those that only this gate keeps out (zero if another gate includes it). In the sample, the gates on metadata come first and are not listed again. There, *Fail it at all* counts among all {{funnel.sample}} conversations, also those that already fail on metadata.

<!-- begin table funnel -->
<!-- end -->

People often correct an agent. They state rules, make exceptions and change their mind less often. Whatever the license
and the state of the code, our patterns find all parts in their order in only {{funnel.pattern}} conversations in
English in the AgentLogs sample, and in {{dataclaw.pattern}} in DataClaw. Table @prevalence@ lists how often later
messages do each of these things.

**Table @prevalence@.** What people do in later messages. The table covers {{funnel.messages}} later messages in {{funnel.talks}} English conversations of the AgentLogs sample, and {{dataclaw.messages}} in {{dataclaw.talks}} of DataClaw, outside of the projects on which we wrote the patterns. These come from only {{dataclaw.people}} people, one of whom wrote {{dataclaw.largest}} of the messages. *Marked* is what our patterns found. A conversation is marked if one of its later messages is. The next two columns come from an audit: how many marked messages really do this, and how many unmarked messages do it too. The last column estimates the real share of messages from both. Its 95% intervals cover only the chance in drawing the judged messages, not how the conversations were chosen.

<!-- begin table prevalence -->
<!-- end -->

How far can such patterns be trusted? We had {{audit.items}} items read: for each row of the table {{audit.marked}}
marked and {{audit.unmarked}} unmarked messages, and some conversations with a marked rule. The readers did not know the
marks. They were AI agents, not people. Two of them judged on their own, and another one settled what they left open.
(When we had corrected small errors in our code, {{audit.later}} of the items were other ones, and new readers judged
these in the same way.) They mostly agreed (Cohen's kappa, with "unclear" as an answer of its own, from
{{audit.kappa_correction}} for corrections to {{audit.kappa_exception}} for exceptions), but readers of the same kind
can share a mistake. The patterns are rough, and the last column corrects for that. Its intervals are wide. The upper
limits for rules, exceptions and changes of mind say little, because one missed message stands for many others. The
funnel counts marks as they are, without this correction. The readers also looked for later work that falls under the
rule, because only then is there something to reuse. Among the conversations in which the last of the three readers,
judging alone, confirmed the rule, such later work was found in {{audit.reuse_agentlogs}} in AgentLogs and in
{{audit.reuse_dataclaw}} in DataClaw.

We draw two conclusions. The situation of T4 is real: people state lasting rules, and later work can fall under them.
Whether they then make an exception to such a rule, as in T5, we did not check. And conversations with the whole pattern
seem to be rare. We did not try to restore the code around them. AI agents wrote our tasks for this purpose, and none of
them is taken from a real conversation. We had decided this before we had these counts.
