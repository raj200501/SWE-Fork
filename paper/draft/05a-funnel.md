### 5.1 What Real Conversations Contain

How often do real conversations contain the parts of such a task? We counted in two public collections that anyone may
download. *AgentLogs* holds {{funnel.total}} conversations with a cloud agent about pull requests. People started most
of them. Most of the others were started by buttons, schedules and programs. We read the metadata of all of them. Their
words are stored in very large logs, so we drew blocks of these logs at random and read the {{funnel.sample}}
conversations in them. *DataClaw* is a tool with which volunteers upload sessions of their terminal agents. We read
{{dataclaw.sessions}} sessions. Copies are left out, and so are the two largest uploads, which hold
{{dataclaw.left_out}} of the bytes.

We sent the conversations through a *funnel*, a row of gates. They have nothing to do with the gates for our own tasks
in Section 5.3. They run in a fixed order, cheap ones first, and every conversation is counted at the first gate that it
fails (Figure @funnel@ and Table @gates@). In AgentLogs, {{funnel.metadata}} conversations ({{funnel.metadata_share}})
pass the gates on metadata. These ask, among other things, whether a person has asked at least twice, whether every
session was completed, whether the state of the code is known for each of them, and whether the license permits use. The
gates on the words are patterns, which we wrote as regular expressions. They remove almost all of the rest. In the
sample, {{funnel.sample_metadata}} conversations pass the first group of gates. In only {{funnel.sample_all}} of them do
the patterns find all parts in their order: a correction, a standing rule, new work, and an exception or a revision.
This corresponds to about {{funnel.estimate}} conversations in the whole collection (95% interval
{{funnel.estimate_low}} to {{funnel.estimate_high}}). The interval covers only the chance in drawing the sample. The
patterns are often wrong, as we show below, and we did not check whether the exception concerns the rule. So the true
number can lie well outside of this interval. In DataClaw, {{dataclaw.all_parts}} sessions have all parts and change
files, but only {{dataclaw.all_gates}} of them also shows its repository and its commit.

![Conversations that pass each gate](figures/funnel.png)

**Figure @funnel@.** How many conversations of AgentLogs remain after each gate. Above, all conversations and their metadata. Below, those of a random sample that pass all gates above, judged by patterns in what people wrote.

**Table @gates@.** The gates of Figure @funnel@. *Rejected here* counts every conversation once, at the first gate that it fails. *Fail it at all* counts it at every gate that it fails, and *Fail nothing else* counts those that only this gate keeps out (zero if another gate includes it). In the sample, the gates on metadata come first and are not listed again.

<!-- begin table funnel -->
<!-- end -->

People often correct an agent. They state rules, make exceptions and change their mind much less often, and our patterns
find all of these parts in one conversation only very rarely. Table @prevalence@ lists how often later messages do each
of these things.

**Table @prevalence@.** What people do in later messages, in conversations in English. *Marked* is what our patterns found. The next two columns come from an audit: how many marked messages really do this, and how many unmarked messages do it too. The last column estimates the real share from both (95% intervals).

<!-- begin table prevalence -->
<!-- end -->

How far can such patterns be trusted? We had {{audit.items}} items read: for each row of the table {{audit.marked}}
marked and {{audit.unmarked}} unmarked messages, and some conversations with a marked rule. The readers did not know the
marks. They were AI agents, not people. Two of them judged on their own, and another one settled what they left open.
They mostly agreed (Cohen's kappa from {{audit.kappa_correction}} for corrections to {{audit.kappa_exception}} for
exceptions), but readers of the same kind can share a mistake. The patterns are rough, and the last column corrects for
that. Its intervals are wide. The upper limits for rules, exceptions and changes of mind say little, because one missed
message stands for many others. The funnel counts marks as they are, without this correction. The readers also looked
for later work that falls under the rule, because only then is there something to reuse. Among the conversations whose
rule this last reader confirmed, they found it in {{audit.reuse_agentlogs}} in AgentLogs and in {{audit.reuse_dataclaw}}
in DataClaw.

We draw two conclusions. The situation of T4 is real: people state lasting rules, and later work can fall under them.
Whether they then make an exception to such a rule, as in T5, we did not check. And conversations with the whole pattern
seem to be rare. We did not try to restore the code around them. So AI agents wrote our tasks for this purpose, and none
of them is taken from a real conversation.
