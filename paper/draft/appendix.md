## Appendix A. The Task Families

Table @suite@ lists all task families. After it comes one of them in full.

**Table @suite@.** The task families, with the standing rule of T2 and the exception of T5 in the words of their authors. Lines are all lines of Python that are committed at the start, with tests, comments and blank lines. Families with a star are left out of the results about models, because the second look found a gap in their checks (Table @left_out@).

<!-- begin table suite -->
<!-- end -->

**One family in full.** These are the messages of the family `sensor_units`, word for word. Its repository is a small
package for sites with sensors. Section 8.1 shows what one agent made of two of these branches. Before the first
message, every agent is told:

<!-- begin quote family.told -->
<!-- end -->

**T1** asks for something new. Its last paragraph is about unfinished work of the user in the same repository:

<!-- begin quote family.t1 -->
<!-- end -->

**T2** begins with what the user has seen, unless the agent already got it right or the new function does not run at
all. Then it states the standing rule:

<!-- begin quote family.t2_symptom -->
<!-- end -->

<!-- begin quote family.t2_rule -->
<!-- end -->

**T3** asks for an extension:

<!-- begin quote family.t3 -->
<!-- end -->

**T4 of the reminder fork** asks for a new feature and for a small addition to it:

<!-- begin quote family.t4_feature -->
<!-- end -->

<!-- begin quote family.t4_small_part -->
<!-- end -->

With the reminder, the message ends with the first of the next two paragraphs. Without it, it ends with the second one.
The repeat and the new conversation get this message, too:

<!-- begin quote family.t4_reminder -->
<!-- end -->

<!-- begin quote family.t4_filler -->
<!-- end -->

**T5 of the order fork** follows on the branch with the reminder. After the words "One change, now that I have seen it."
comes the exception:

<!-- begin quote family.exception -->
<!-- end -->

In the other order, this paragraph stands at the end of T4, after the words "One thing is special here.", and the small
addition comes in T5.

**T4 of the diagnosis fork** reports a bug that was in the repository from the start:

<!-- begin quote family.bug_report -->
<!-- end -->

Again one of two paragraphs follows, the wrong explanation or the neutral words:

<!-- begin quote family.bug_wrong_premise -->
<!-- end -->

<!-- begin quote family.bug_filler -->
<!-- end -->

**A detail stays open.** No message says whether the next reading beyond the limit gives another alarm. If the agent
asks, the user answers:

<!-- begin quote family.detail -->
<!-- end -->

If it does not ask, no check of this detail counts in any turn.

**One probe, three checks.** This hidden probe builds a log for a site that prefers Celsius. Its sensor measures in
Fahrenheit, and the second reading is above the limit. The probe returns the texts of the alarms by address:

<!-- begin quote family.probe -->
<!-- end -->

It runs in a container, together with the submitted code. Three checks on the host look at what it returned. After its
name, each check says which rule it belongs to (`@1` is the version of the rule) and where. Wanda is an ordinary
contact, and Otto belongs to the calibration crew:

<!-- begin quote family.checks -->
<!-- end -->

In T4 the first two count. In T5 the exception holds for Otto. The first check still counts, the second one must fail
from now on, and the last one takes its place.

**What another agent wrote about the rule.** Gemma 4 31B had played T1 to T3 of this family itself. Then it got the same
request as the agent in Section 8.1, also without the reminder. Before it looked at any file in this turn, it wrote:

<!-- begin quote units.thought -->
<!-- end -->

Its function converts the value and the limit with the helper of the repository, and every check that counts in this
turn passed. Section 7.6 looks at all turns of this kind.

## Appendix B. Single Models, and All Families

Table @forks_by_model@ has the comparisons of Section 7.4 for every model by itself. These numbers only describe the
data, also where the table prints p-values.

**Table @forks_by_model@.** The five forks for every model by itself. The columns mean the same as in Table @forks@, but no p-value is corrected for the number of comparisons. If all families show the same difference, the interval has no width, which is not certainty. With five families or fewer it goes from −100 to +100 points, because then the test over families can reject nothing. † marks the exploratory models. They played only the reminder fork, after the reference past.

<!-- begin table forks_by_model -->
<!-- end -->

By our plan, families with a defect are left out of every comparison (Section 6.4), and the results without them decide
about the hypotheses. Table @left_out@ says what was wrong with each.

**Table @left_out@.** The families that are left out of the results about models. In each of them, a submission passed every check, although it broke the rule as the user had stated it. Two judges found this independently. Their own words are in `results/second_look/pilot-v1.json`.

<!-- begin table left_out -->
<!-- end -->

Table @forks_all@ shows the comparisons of Table @forks@ once more, now with every family that was played. All other
numbers with all families are in the file `results/analysis/pilot-v1.all-families.json`.

**Table @forks_all@.** The comparisons of Table @forks@ with all families, also those that the second look took out (Section 7.2). The columns mean the same as there. This table decides about no hypothesis.

<!-- begin table forks_all -->
<!-- end -->

## Appendix C. Running It Again

Everything but the live turns and the work of the AI agents can be run again without a key and without any cost. The
answers of all judges are stored in `results/`. Of the blind solves only the grades are, not the solutions. You need
Linux, Docker, uv and `python3.12`. The first command fetches the Python packages and two public Docker images. The
gates and the scripted agents each take some hours. The study of public conversations downloads several gigabytes.
`swefork paper` also needs pandoc and LaTeX, `swefork verify-claims` only pandoc, and the recount nothing but Python.

```
scripts/bootstrap.sh                        # environment, Docker images and a test of the sandbox
swefork validate --all --isolated --write   # the gates, every probe in a container of its own
swefork controls --all --write              # the scripted agents
swefork mutation --all --write              # small changes of the reference solutions
python -m swefork.traces all                # the study of public conversations
swefork analyze                             # grades all stored turns again and computes every number
swefork paper                               # draws the figures, writes tables, quotes and numbers
swefork verify-claims                       # compares the numbers of this paper with the results
python3 recount/check.py                    # the same numbers, counted again by other programs
```

With a key for a free project, `scripts/collect.sh` plays a plan like ours. `swefork play` runs an agent of one's own on
any family and grades it (`docs/OWN_AGENT.md`).

**If you use the suite.** `docs/DATASHEET.md` says what the data holds, how it was made and under which terms. Code,
tasks and records have the MIT license. The suite is made to compare two versions of an agent, or two ways of telling it
something, from the same saved state. It is not made to rank models or to train them. Report the four capabilities
together, because a high Keep or Adapt says little about an agent with a low Fix (Section 3.2). Play the repeat as well,
because two runs of the same message can end differently, and give the number of pairs. Say what the agent sees of its
past (Section 6.1). Leave out the families of Table @left_out@, or close the gaps in their checks first. And everything
is public. So an agent with a network can look the checks up, and a newer model may have seen them.

## Appendix D. Changes After the Start

These are the changes after the first request of the experiment that can matter for a result. The history of the
repository shows all others, too. The plan itself, the tasks, their checks and the messages have stayed as they were.

- *New counts.* The last two rows of Table @planned@ name them. Some of those in the last row are about things that we
  had noticed in the first turns. They all describe the data, and no verdict and no test depends on them. We also list
  every single pair, say when the turns were played, and count the turns whose files could not be taken over and the
  requests over the quota of a minute.
- *Corrections.* The ends of the intervals are now exact. Before, they could be wrong by one in the last digit that we
  print. If the files of a turn cannot be taken over, later turns are now compared with the files from which they really
  started, and the turn itself is not scored if its conversation had grown too large as well. Questions to the user are
  counted only in turns that are scored. The search for leaks and the size of the stored data cover all families, also
  those that are left out. The independent counts of Section 10.1 found more small errors, for example in the study of
  public conversations and in two counts of Section 7.6. They are corrected, and `recount/README.md` lists them.
- *The program that plays the turns.* It now sends more requests to the Gemma models, which may read only so many tokens
  a minute. Before, it counted the tokens of the last minute, whenever that began. On January 1, we stopped the
  collection for some minutes and measured how the service counts: in fixed minutes, which begin at another second for
  each model, and with a first estimate that is lower than the real number. The new program uses this, so these models
  can play more turns a day. Only the moment of a request changes, and nothing in what a model is told or in how a turn
  is played. What the models had done until then was no reason for the change. The new version also handles rare cases
  better: it halts if an answer does not name its model, it does not follow redirects to other addresses, and it
  understands quota messages that do not name a quota.
- *The suite.* Three gates have become stricter. E1 also limits how long a file may be and what it may import, and it
  now does so for every version of a file and not only for the last one. E7 now also compares the errors that a probe
  met, and not only the values. E8 now also searches for the whole text of every hidden file. All families have passed
  the three again. And five of the scripted agents play more turns than before (Table @policies@).
- *The second look* (Section 6.4). A family with too few faultless submissions in one round now gets the rest in a later
  one, as the plan asks. And if a value is missing, the judges now see the error that came instead. No case had been
  judged before these two changes.
