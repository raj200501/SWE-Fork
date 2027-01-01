# How common is the pattern in real conversations?

The tasks of SWE-Fork were written by AI agents, and all follow one pattern: a person corrects the agent and states a
standing rule, later asks for new work in which the rule matters too, and later makes an exception in one place. How often does
that happen in real conversations with coding agents, and how many of these could in principle become such a task?

- **Corrections are common, standing rules less so.** After an audit we estimate that 52% [40, 66] of the follow-up
  messages in AgentLogs and 19% [10, 36] in DataClaw correct the agent. 6.9% [2.1, 26] and 6.0% [1.2, 25] state a rule.
- **The whole pattern seems rare.** Regular expressions find its parts, in this order, in 0.33% [0.20, 0.52] of the
  AgentLogs conversations with follow-ups and in 1.9% [0.91, 3.5] in DataClaw. This is rough in both directions. About
  half of the rules they mark are not rules, but in AgentLogs they also seem to miss most rules, exceptions and
  revisions, so the true share may be higher.
- **Few conversations could become a task.** Of 363,624 in AgentLogs, 45,571 pass the gates on metadata. An estimated
  60 [19, 145] of these also pass the gates on words, so they have all parts of the pattern, as marked by the
  expressions. In DataClaw 24 of the 3,951 sessions that were read have all parts and edit a file. Only 1 also shows a
  repository and a commit, but an export shows these only by chance.
- **No task in SWE-Fork was reconstructed from these sessions**, and we did not try to rebuild one.

Brackets hold 95% intervals. All numbers come from the files in `results/traces`. A test compares the tables and the
main sentences with them.

## The collections, consent and privacy

| | AgentLogs | DataClaw |
|---|---|---|
| What it holds | tasks for a cloud agent on GitHub, most of them given by people | sessions with agents in a terminal |
| Source on Hugging Face, license | `risenlab/agentlogs`, CC BY 4.0 | 49 personal uploads with the tag `dataclaw`, 20 of them copies, MIT |
| What was read | metadata of 363,624 conversations, words of a sample | 3,951 sessions in 27 of 29 distinct uploads. The two largest, with 74% of the bytes, were left out to stay below 3 GB of downloads. |

- **Consent.** AgentLogs was "collected without requiring opt-in from developers"
  ([abstract](https://arxiv.org/abs/2608.29204)), and its logs show user names and messages. GitHub allows research on
  public, non-personal information only for open-access publications
  ([section 7](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies)).
  In DataClaw people shared their own sessions after redaction, but others can still appear in them.
- **Privacy.** The results, the code and this page hold no names, no repository owners and no text of messages.
  `audit_labels.json` lists the public ids of the 350 judged rows, so that anyone can check them. An id leads to a real
  conversation: please do not use it to look at people. Downloads stay outside Git. Delete them after use.
- **Open data only.** The code refuses a dataset unless the Hub says that its field `gated` is false. A download that
  works would prove nothing, because a machine may attach a token without telling.

## Which conversations could become a task

A task needs code that can be restored (`one_pull_request`, `head_commits`, `all_completed`) and reused
(`permissive_licence`), a person who speaks more than once (`two_human_requests`, and `typed_followup` because buttons
state no rules), words that are known, the person's own and English, and then the parts of the pattern in their order: a
correction, a standing rule in the same or a later message, new work in a later one, and an exception or a revision in a
still later one.

A conversation is rejected at the first gate it fails and counted there once. The program stops if the parts do not add
up to the total. Apart from that, the last two columns show how many fail a gate at all, and how many fail no other one.

**AgentLogs, metadata of all 363,624 conversations.** 45,571 pass (13%). It would be 50,362 if the undocumented event
`api_call_received` came from people; we count it as automatic. In 52,584 conversations (14%) no session counts as a
person's request. Buttons, schedules and programs started most of these.

| Gate | Rejected here | Left | Fail it in total | Fail no other gate |
|---|--:|--:|--:|--:|
| Does it have a recorded session? `has_session` | 10,192 | 353,432 | 10,192 | 0 |
| Is it about exactly one pull request? `one_pull_request` | 19,673 | 333,759 | 22,839 | 1,416 |
| Did people start two or more of its sessions? `two_human_requests` | 248,938 | 84,821 | 276,255 | 0 |
| Did a person type one of the later requests? `typed_followup` | 129 | 84,692 | 276,422 | 16 |
| Is the head commit known for every session? `head_commits` | 8,007 | 76,685 | 62,976 | 3,772 |
| Did every session complete? `all_completed` | 11,190 | 65,495 | 54,638 | 7,608 |
| Does the repository have a permissive license? `permissive_licence` | 19,924 | 45,571 | 119,992 | 19,924 |

Of the 19,924 conversations that the last gate rejects, 4,389 are about repositories without a license, and 6,768 about
repositories whose license GitHub did not recognize.

**AgentLogs, the words of a random sample.** We read 200 of 2,522 row groups of the logs, with 27,010 conversations.
3,768 of these pass the gates above. The last column applies the shares to all 45,571. It is slightly too low, because
the last conversation of a row group may go on in the next one, which we did not read. 43 of the 3,768 are last ones.
33 of these miss words, but only 277 of the other 3,725.

| Gate | Pass it and all before | Share | Estimated number in AgentLogs |
|---|--:|--:|--:|
| Are the words behind every request known? `human_text_recovered` | 3,458 | 92% [89, 94] | 41,822 [40,639, 42,798] |
| Is anything of a follow-up left after cleaning? `own_words` | 3,169 | 84% [80, 88] | 38,327 [36,514, 39,903] |
| Are the follow-ups in English? `english` | 3,019 | 80% [75, 85] | 36,512 [34,200, 38,538] |
| Does a follow-up correct the agent? `correction` | 1,824 | 48% [45, 52] | 22,060 [20,437, 23,688] |
| Does the same or a later one state a standing rule? `standing_rule` | 119 | 3.2% [2.4, 4.0] | 1,439 [1,108, 1,836] |
| Does a later one ask for new work? `work_after_rule` | 35 | 0.93% [0.60, 1.4] | 423 [276, 621] |
| Does a still later one make an exception or a revision? `exception_or_revision_after_rule` | 5 | 0.13% [0.041, 0.32] | 60 [19, 145] |

**DataClaw, the sessions that were read.** Exports have no field for a repository or a commit, so these show only if a
command printed them. The second row leaves both gates out. Each row adds up to 3,951.

| Rejected because | a program's session | one message | no edit | no repository | no commit | no own words | not English | no correction | no rule with or after it | no new work after that | no exception or revision after that | **Left** |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| With all gates | 97 | 1,569 | 660 | 1,530 | 60 | 0 | 23 | 0 | 9 | 0 | 2 | **1** |
| Without these two | 97 | 1,569 | 660 | – | – | 29 | 237 | 475 | 754 | 57 | 49 | **24** |

These counts include 1,755 sessions of projects that served to write the expressions. 4 of the 24 are among them, and so
is the only one that passes all gates.

## How often people say these things, and how often the expressions are wrong

A correction says that the agent's work is wrong or incomplete ("The export still drops the last row."). A standing rule
holds beyond the edit at hand ("Never log passwords."). A scoped exception limits something to some places ("Only on the
admin page."). A revision changes an earlier wish of the same person ("On second thought, keep the first layout."). The
examples are invented. Quotes, code, logs and templates are removed first. First messages are not judged.

**Audit.** From conversations that had no part in writing the expressions, 350 items were drawn: for every label and
collection 20 marked and 20 unmarked messages, and 30 conversations with a marked rule. Two readers judged them without
knowing the marks. A third settled 16 of them: 4 contradictions and 12 with an "unclear". **All three are AI
agents of the same kind, not people.** With a message they saw up to four earlier ones of the person, but nothing that the agent wrote.

| | Conversations marked | Messages marked | Marks that are right (precision) | Misses among unmarked | Corrected share of messages |
|---|--:|--:|--:|--:|--:|
| AgentLogs, correction | 59% [56, 62] | 46% [43, 48] | 90% [70, 97] | 20% [8.1, 42] | 52% [40, 66] |
| AgentLogs, standing rule | 7.7% [5.5, 10] | 3.8% [2.8, 5.0] | 55% [34, 74] | 5.0% [0.89, 24] | 6.9% [2.1, 26] |
| AgentLogs, scoped exception | 4.4% [3.7, 5.0] | 2.0% [1.7, 2.4] | 55% [34, 74] | 5.0% [0.89, 24] | 6.0% [1.2, 25] |
| AgentLogs, revision | 2.4% [2.0, 2.9] | 1.1% [0.91, 1.3] | 25% [11, 47] | 5.0% [0.89, 24] | 5.2% [0.40, 25] |
| DataClaw, correction | 59% [46, 71] | 25% [20, 32] | 45% [26, 66] | 10% [2.8, 30] | 19% [10, 36] |
| DataClaw, standing rule | 12% [7.6, 17] | 2.0% [0.25, 7.0] | 55% [34, 74] | 5.0% [0.89, 24] | 6.0% [1.2, 25] |
| DataClaw, scoped exception | 11% [6.5, 17] | 1.8% [1.1, 2.7] | 60% [39, 78] | 0% [0, 16] | 1.1% [0.64, 18] |
| DataClaw, revision | 7.1% [3.0, 14] | 0.86% [0.47, 1.4] | 40% [22, 61] | 0% [0, 16] | 0.34% [0.16, 17] |

Shares are among English conversations whose words are all known: 5,721 with 14,102 follow-ups in AgentLogs and 1,098
with 10,458 in DataClaw. Precision and misses have Wilson intervals. How the other intervals are made is told below.

| | Correction | Standing rule | Scoped exception | Revision | Reuse |
|---|--:|--:|--:|--:|--:|
| Same answer of the first two readers | 72 of 80 | 78 of 80 | 79 of 80 | 77 of 80 | 29 of 30 |
| Cohen's kappa | 0.82 | 0.94 | 0.97 | 0.87 | 0.92 |
| Settled by the third | 9 | 2 | 1 | 3 | 1 |

- **Marked shares.** Conversations of one person, or about one repository, can be alike, and three of the 16 people in
  DataClaw supply 75% of them. So the limits are exact binomial ones for as many independent conversations or messages
  as would tell the same ([Korn and Graubard, 1998](https://www150.statcan.gc.ca/n1/en/catalogue/12-001-X19980024356)).
  We tried them in 18 invented cases with the group sizes of each collection, 1,000 times each. For conversations they
  held the true share 94% of the time on average. The worst case was a rare thing that differs much between people or
  repositories: 80% in DataClaw and 88% in AgentLogs. For messages it was the same in AgentLogs. In DataClaw, where one
  person wrote 44% of them, it was only 88% on average and 48% in the worst case.
- **Corrected share.** Each judged message counts for as many as it stands for, and the distances to the exact limits of
  both groups are combined as the root of the sum of squares ([MOVER](https://doi.org/10.1016/j.csda.2008.09.033)).
  In 56 invented cases, each audited 1,000 times, the interval held the true share at least 97% of the time. With
  Wilson limits it would have been 86% in the worst case. The sampling of conversations is not part of the interval.
- **Weak upper limits.** For the three rare labels, one unmarked message stands for more messages than all marked ones
  together. So the audit tells how often a mark is wrong, but hardly how much the expressions miss. At face value they
  catch 30% of the rules, 18% of the exceptions and 5.3% of the revisions in AgentLogs, but each of these numbers hangs
  on a single miss.
- **Settling.** Pasted output alone was judged as no correction, though the expressions count a pasted failure as one.
  The second reader's answers alone would give 45% corrections in AgentLogs, the first one's 23% in DataClaw.
- **Reuse.** Later work falls under the rule in 2 of 15 AgentLogs conversations with a marked rule, 13% [3.7, 38], and
  in 6 of 15 in DataClaw, 40% [20, 64]. The third reader, judging alone, found a real rule in 21 of the 30. Among these
  it is 2 of 10 and 6 of 11. Where the expressions see new work after the rule it is 7 of 12, elsewhere 1 of 18.

## What this shows, and what not

- People correct agents often, they also state lasting rules, and later work can fall under these. All of this occurs in
  both collections. It does **not** show that the pattern is common or that our tasks are typical.
- The audit corrects shares of messages only. Shares of conversations and the last gates count marks. Many of the 60
  conversations would probably not survive a reading. Missed ones would add to them, and nobody knows how many.
- Only the order of the parts was tested, not whether they belong together. The new work need not fall under the rule,
  and the exception or the revision need not concern it.
- We made the order stricter after we had seen a first count. In that one, only the new work and the exception or
  revision had to come after the rule. With the looser order, 10 conversations of the sample pass all gates instead
  of 5, an estimated 121 [56, 227] in AgentLogs, and the whole pattern is found in 0.59% [0.41, 0.84] of the AgentLogs
  conversations with follow-ups and in 3.5% [2.0, 5.5] in DataClaw.
- Passing all gates means having the parts. Nobody checked whether code, tests and surroundings can be restored.
- The three readers are the same kind of AI agent and may share mistakes that agreement cannot reveal.
- Not covered: rules in first messages, other languages, and AgentLogs prompts from before the middle of September 2025.
  Comments that programs write under people's accounts count as people's, unless they are signed.
- The expressions were written with other conversations, but most DataClaw people and a few AgentLogs repositories are
  in both parts, and a few small changes came after a first run had shown the totals. The first characters of messages
  were listed over all DataClaw uploads, to find texts that programs insert.

## Run it again

```bash
.venv/bin/python -m swefork.traces audit    # the audit from the stored answers: seconds, no download, no extra package
uv pip install duckdb                       # needed for the rest, tested with 2.0.1
.venv/bin/python -m swefork.traces all      # 4.5 GB of downloads into var/traces, then a few minutes and 1 GB of memory
.venv/bin/pytest tests/unit/test_traces.py  # invented conversations, and the numbers of this page
```

All revisions are pinned, and the same files give the same results to the byte. We downloaded them on January 1, 2027.
`all` stops if the sample that it draws is not the one that was judged. For new readers run `sample`, add the files that
`audit.collect` names, run `collect`.

AgentLogs dataset by RISEN Lab, licensed under CC BY 4.0. We thank everyone who shared sessions in DataClaw.
