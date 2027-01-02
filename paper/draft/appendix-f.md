## Appendix F. The Public Conversations

This is the method behind Section 5.1, with all counts. `docs/TRACE_FUNNEL.md` in the repository has more detail, for
example what exactly we counted as a message.

**The collections.** Most conversations of AgentLogs are about one pull request. People started most of them. Most of
the others were started by buttons, schedules and programs. We read the metadata of all conversations in [its
dataset](#ref-agentlogs_card). Their words are stored in very large logs, so we drew blocks of these logs at random and
read the {{funnel.sample}} conversations that begin in them. From DataClaw we read {{dataclaw.sessions}} sessions.
Copied uploads are left out, and so are sessions that begin with the same two messages as a longer one. Also left out
are the two largest uploads, which hold {{dataclaw.left_out}} of the bytes of all distinct ones, because they did not
fit under our download limit.

**The filters.** We sent the conversations through a *funnel*, a row of filters in a fixed order, cheap ones first.
Every conversation is counted at the first filter that it fails (Table @gates@). A conversation in AgentLogs is a row of
*sessions*. Each session is one run of the agent, started by a request from a person, a button or a program. (In
DataClaw, *session* means a whole conversation.) The first seven filters look only at metadata, so we could use them on
the whole collection: {{funnel.metadata}} conversations ({{funnel.metadata_share}}) pass them. The other seven look at
what people wrote, so we could use them only on the sample. Three of these ask whether the words are known, whether they
are the person's own and not only a button's text or a quote, and whether most of them are English. The last four are
the patterns. They look for the parts of our tasks in their order. In the sample, {{funnel.sample_metadata}}
conversations pass the filters on metadata, and {{funnel.sample_all}} of these pass all others, too.

In our first count, only the new work and the exception or change of mind had to come after the rule. We made the order
stricter after we had seen the result. In the first order, {{funnel.looser}} conversations of the sample pass, which
corresponds to about {{funnel.looser_estimate}} in all of AgentLogs.

In DataClaw, the patterns find all parts in {{dataclaw.all_parts}} sessions that change files. Only
{{dataclaw.all_gates}} of them also show their repository and their commit, for which the exports have no field. One of
these comes from the projects on which we wrote the patterns. (Section 5.1 also gives another count,
{{dataclaw.pattern}}. It leaves out these projects and includes sessions that change no file.)

**Table @gates@.** The filters of Figure @funnel@, in their order. *Rejected here*: conversations that pass all filters above and fail this one. *Left*: what remains. *Fail it at all*: conversations that fail this filter, whether or not they also fail another one. *Fail nothing else*: conversations that fail only this filter. Where this is zero, all that fail it also fail another one: without a recorded session, for example, there cannot be two sessions by people. In the lower part, *Fail it at all* counts among all {{funnel.sample}} conversations of the sample, also those that already fail on metadata.

<!-- begin table funnel -->
<!-- end -->

**The patterns and the audit.** Table @prevalence@ lists how often people do each of these things in later messages,
whatever the license and the state of the code. How far can such patterns be trusted? AI agents, not people, read
{{audit.items}} items without knowing the marks: for each row of the table {{audit.marked}} marked and
{{audit.unmarked}} unmarked messages, and {{audit.rules}} conversations with a marked rule. Two readers judged every
item on their own, and another one decided where they differed or were unsure. The first two mostly agreed. Cohen's
kappa, which is one for full agreement and zero for as much as chance would give, was between {{audit.kappa_correction}}
for corrections and {{audit.kappa_exception}} for exceptions, with "unclear" as an answer of its own. But readers of the
same kind can share a mistake. (Later we corrected small errors in our code and drew the items again in the same way.
{{audit.later}} of them were different ones then, and new readers judged these.)

The patterns are rough. The last column of the table corrects for that, but its intervals are wide. The upper limits for
rules, exceptions and changes of mind say little, because one missed message stands for many others. The funnel counts
marks as they are, without this correction, and we did not check whether an exception concerns the rule before it.

In the conversations with a marked rule, the readers also looked for later work that falls under this rule, because only
then is there something to reuse. Whether the marked rule really is one, only the last of the three readers checked.
Where it is one, such later work was found in {{audit.reuse_agentlogs}} conversations in AgentLogs and in
{{audit.reuse_dataclaw}} in DataClaw.

**Table @prevalence@.** What people do in later messages of English conversations. AgentLogs: {{funnel.messages}} later messages in {{funnel.talks}} conversations of the sample. DataClaw: {{dataclaw.messages}} in {{dataclaw.talks}}, without the projects on which we wrote the patterns. The messages from DataClaw come from only {{dataclaw.people}} people, one of whom wrote {{dataclaw.largest}} of them. *Marked* is what our patterns found. A conversation is marked if one of its later messages is. The next two columns come from the audit: how many of the judged marked messages really do this, and how many of the unmarked ones do it too. The last column corrects the share of marked messages with these two columns. Its 95% intervals cover only the chance in drawing the judged messages, not how the conversations were chosen.

<!-- begin table prevalence -->
<!-- end -->
