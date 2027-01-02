The first turn began on {{collected.from}}, and the last one ended on {{collected.to}}. In this time the four main
models finished {{collected.main}} scored turns in all families, and the exploratory models {{collected.small}}. [[How
far: every main model has at least one complete tree in every family, the Gemma models have … | what is missing.]]
[[versions = one: Every answer named the model that we had asked for. (It gives no number of a version, so we would not
have noticed a change behind the name.) | several: WRITE which versions, and from when to when]] Table @completion@
shows what became of every planned turn. A turn that was cut and never finished is not counted as a failure of the
model.

After the end we computed all grades again from the stored observations. In {{regraded}} turns of the families that we
keep (see below), this changed the result of a check. We also searched the conversation after each of
{{leaks.conversations}} turns, those of the script and of all families included, for the marker string in the file with
the hidden probes, and found it in {{leaks.found}}. (The list of expected values is another file. It has no marker, but
it never enters a container with an agent or its code.)

**The second look.** The judges looked at {{look.checks}} cases in which a check had rejected a submission. Every check
that had rejected one is among them at least once (Section 6.4). In {{look.wrong}} cases they found that the work was
wrong, in {{look.unfair}} that the check was unfair, in {{look.misleading}} that a message was misleading, and in
{{look.unsure}} they were unsure. The judges also looked at {{look.objections}} objections of the simulated user to work
without a failed check [[...]]. And they looked at {{look.accepted}} submissions in which no check had failed. In
{{look.right}} of them they found no fault either, in {{look.other}} another fault that our checks do not look for, and
in {{look.broken}} that the rule was broken. So {{look.left_out}} family is left out for all models: `jsonl_pipeline`.
Its rule wants every rejected record to be noted with the number of its line. After a CSV field that contains a line
break, one submission noted the wrong line, and no check noticed. [[MORE FAMILIES, IF ANY, EACH WITH ITS REASON.]]

All results of live turns below are without this family. Only these count everything that was played: Table
@completion@, Table @service@, the search for the marker string, and the size of the stored data (Appendix G). The
comparison with all families is also given, in Section 7.4 and Appendix B.
