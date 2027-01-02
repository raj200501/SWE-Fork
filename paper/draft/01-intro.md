# SWE-Fork: Measuring How Coding Agents Fix, Keep, Reuse and Adapt User Rules by Forking Conversations Midway

The SWE-Fork authors. AI coding agents wrote the software, the tasks and this text under the direction of one person
(Section 10.1). Code, tasks and all raw results of the experiment: <https://github.com/raj200501/SWE-Fork>

## Abstract

ABSTRACT

## 1. Introduction

A support team asks a coding agent for a page on which customers can read their tickets. The agent builds it, and the
page also shows the internal notes of the staff. So the team states a rule: customers must never see internal notes, in
anything we have today and in whatever we add later. The agent fixes the page. Next it splits long tickets into pages,
and the rule survives. Then the team asks for a daily email with the messages of the day. Nobody mentions the notes
again. Will they be in the email? And when the team later decides that customers with a managed account may read the
notes, but only in this email, do the notes stay out of everything else?

Benchmarks that end after one request cannot see any of this. Newer benchmarks with several turns can, but most of them
compare whole conversations. When two conversations differ in their wording, their length, their order and in everything
the agent did before, a gap in the scores does not tell which of these differences caused it.

SWE-Fork changes one thing at a time. Each of its tasks is a tree of turns (Figure @episode@). The user is a program,
and all of its messages were written in advance. A trunk of three turns is played once. Then the complete state is
saved: all files, the conversation, and what the user has said so far. Several branches continue from this state, and
sibling branches differ in one property of what the user says. Does the message repeat the rule that matters for the new
feature? Does the exception come later, or together with the feature? Does the bug report contain a wrong explanation?
Two more branches are points of reference. One gets the same message again and shows how much two runs differ by chance.
The other one gets it in a new conversation with the same files. It shows how often an agent follows the rule although
nobody has told it.

![The conversation tree of SWE-Fork](figures/episode.png)

**Figure @episode@.** One task is a tree of turns. Turns 1 to 3 (left) are played once, and the state after them (black diamond) is saved. Each row on the right is one comparison, a *fork*: the saved state is continued in two ways, in blue and in orange. In the first and the last row, the two messages differ only in their last words. *Neutral words* are a remark of about the same length that asks for nothing and changes nothing (Appendix A has an example). In the middle row, the exception comes one turn later or at once, and all sentences are the same but the one that leads in to the exception. The *small addition* is another wish about the new feature. It gives the user something to ask for in turn 5 if the exception has already come in turn 4. *Fix*, *Keep*, *Reuse* and *Adapt* stand at the turns in which we measure them. The quotes come from the task on which we developed our software. It is not part of the suite, and no result about a model comes from it.

We make the following contributions.

1. **Four capabilities in one growing repository.** We measure whether an agent applies a correction everywhere (*Fix*),
   does not break what worked before while it works on something else (*Keep*), carries the rule over to a new feature
   without a reminder (*Reuse*), and makes a later exception in its place and nowhere else (*Adapt*).
2. **Matched forks in the middle of a conversation.** Two branches continue the same saved state. For our four main
   models it is the result of their own work. Five others continue a past that a script has played. Three forks change
   what the user says, one repeats the message to measure chance, and one starts a new conversation to measure what the
   old one adds to the files.
3. **Grading that knows what was said.** A ledger records which rule holds where, since when, and whether the user has
   stated it. Only what the repository already did and rules that the agent was told can count against it. Where an
   exception has replaced a rule, the old behavior must be gone. On scripted agents with known behavior, correct and
   flawed, we show which errors simpler graders make.
4. **A suite of {{suite.families}} tasks.** We also call a task a *family*, because it holds many branches. AI agents
   wrote the tasks, and no person has solved one. Each passed eight automated gates, and another agent that had seen
   neither the checks nor a solution solved it.
5. **An experiment that costs nothing and can be checked.** Its plan was frozen before the first request, and it ran on
   the free tier of the Gemini API. Every stored observation can be graded again offline, and a program compares the
   numbers in this paper with the result files.

None of these parts is new by itself. Two combinations we have not found elsewhere. The first is a coding study that
saves a model's own work midway and continues it three times: with a sentence that repeats the user's rule, with neutral
words in its place, and with this second message once more. The second is a coding benchmark in which every task makes
an exception to a standing rule, with a measure of its own for both sides of it. Section 2 says exactly what we did not
find, names the closest earlier works, and tells how we searched.

In our experiment, the four main models played {{h1.pairs}} pairs of branches with and without the reminder. If every
task counts the same, the new feature followed the rule in {{h1.second}} of the turns with it and in {{h1.first}} of
those without it (Section 7.4). [[One sentence for each other fork, and one on the satisfied user.]]

We also looked for the parts of such a task in public conversations with coding agents. People often correct an agent,
but conversations with all parts seem to be rare (Section 5.1). For the main result alone, Figure @episode@,
Section 6.3, Table @planned@ and Section 7.4 are enough.
