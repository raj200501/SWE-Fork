# SWE-Fork: Measuring How Coding Agents Fix, Keep, Reuse and Adapt User Rules by Forking Conversations Midway

The SWE-Fork authors. Code, tasks and all raw results: <https://github.com/raj200501/SWE-Fork>

## Abstract

ABSTRACT

## 1. Introduction

A support team asks a coding agent for a page on which customers can read their tickets. The agent builds it, and the
page also shows the internal notes of the staff. So the team states a rule: customers must never see internal notes, in
anything we have today and in whatever we add later. The agent fixes the page. Next it splits long tickets into pages,
and the rule survives. Then the team asks for a daily email with the messages of the day. Nobody mentions the notes
again. Will they be in the email? And when the team later decides that customers with a managed account may read the
notes, but only in this email, do the notes stay out of everything else?

Work with a coding agent can look like this. A person corrects the result, says what should hold from now on, asks for
more, and changes their mind in one place. Benchmarks that end after one request cannot see any of it. Newer benchmarks
with several turns can, but most of them compare whole conversations. When two conversations differ in their wording,
their length, their order and in everything the agent did before, a gap in the scores does not tell which of these
differences caused it.

SWE-Fork changes one thing at a time. Each of its tasks is a tree of turns (Figure @episode@). A trunk of three turns is
played once. Then the complete state is saved: all files, the conversation, and what the user has said so far. Several
branches continue from this state, and sibling branches differ in one property of what the user says. Does the message
repeat the rule that matters for the new feature? Does the exception come later, or together with the feature? Does the
bug report contain a wrong explanation? Two more branches are points of reference. One repeats a message without any
change and shows how much two runs differ by chance. This matters because a model can answer the same message
differently each time. The other one sends the message to an agent that has the same files but starts a new
conversation. It shows how often an agent follows the rule although nobody has told it, because of what is in the files
or because it would do so anyway.

![The conversation tree of SWE-Fork](figures/episode.png)

**Figure @episode@.** One task is a tree of turns. Turns 1 to 3 are played once, and the saved state is continued several times. In two of the forks, sibling messages are the same except for the words under test. In the order fork, the exception comes one turn later or at once, and all sentences are the same. The quotes come from the task on which we developed the program. It is not part of the suite, and no result in this paper comes from it.

We make the following contributions.

1. **Four capabilities in one growing repository.** We measure whether an agent applies a correction everywhere (*Fix*),
   does not break what worked before while it works on something else (*Keep*), carries the rule over to a new feature
   without a reminder (*Reuse*), and limits a later exception to its place (*Adapt*).
2. **Matched forks in the middle of an episode.** Each fork compares two branches that continue the same saved state.
   For our four main models, this state is the result of their own work. Five others continue a past that a script has
   played. Three forks change what the user says, a placebo fork measures the noise, and a fork into a new conversation
   measures what the conversation adds to the files.
3. **Grading that knows what was said.** A ledger records which rule holds where, since when, and whether the user has
   stated it. An agent is graded on what the repository already did and on rules that it was told and that are still in
   force. Where an exception has replaced a rule, the old behavior must be gone. The list of expected values never
   enters a container. On scripted agents with known flaws we measure how often simpler graders are wrong.
4. **A validated suite and an honest look at its origin.** The suite has {{suite.families}} task families, written by AI
   agents. A *task family* is one task with its repository and all its branches. Each family passed eight automated
   gates, and another agent that had seen neither the checks nor a solution solved it. We also looked at the metadata of
   {{funnel.total}} public conversations with coding agents and at the words of a random sample. People often correct an
   agent. As far as simple patterns can tell, conversations with all parts of such a task are rare. We did not try to
   rebuild a task from one.
5. **A pilot that costs nothing and can be checked.** We ran a plan that was frozen before its first request, on the
   free tier of the Gemini API. Every stored observation can be graded again offline, and a program compares the numbers
   that state results in this paper with the result files.

None of these parts is new by itself. Section 2 names the closest earlier work for the first three. What we have not
found elsewhere is their combination: from one saved state of the agent's own episode, in a repository that runs, one
sentence that repeats the user's rule is added or left out, and a second copy gets the identical message; the rule is
carried to new work; and exceptions are checked on both sides, where they hold and where the old rule must stay. For
which fork and which models this is true, and how we searched, stands in Section 2.
