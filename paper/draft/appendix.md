## Appendix A. One Task Family in Full

These are the messages of the family `sensor_units`, word for word. Its repository is a small package for sites with
sensors. Section 8.1 shows what one agent made of two of these branches. Before the first message, every agent is told:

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

With the reminder, the message ends with the first of the next two paragraphs. Without it, and in the two copies of that
branch, it ends with the second one:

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
name, each check says which rule it belongs to and where. Wanda is an ordinary contact, and Otto belongs to the
calibration crew:

<!-- begin quote family.checks -->
<!-- end -->

In T4 the first two count. In T5 the exception holds for Otto. The first check still counts, the second one must fail
from now on, and the last one takes its place.

## Appendix B. The Comparisons With All Families

By our plan, a family with a defect is left out of every comparison (Section 6.4), and the results without it answer the
hypotheses. Table @forks_all@ shows the same comparisons with every family that was played. All other numbers with all
families are in the file `results/analysis/pilot-v1.all-families.json`.

**Table @forks_all@.** The comparisons of Table @forks@ with all families, also those that the second look took out (Section 7.2). The columns mean the same as there. No hypothesis is decided by this table.

<!-- begin table forks_all -->
<!-- end -->

## Appendix C. Running It Again

Everything but the live turns and the work of the AI agents can be run again without a key and without any cost. The
answers of all judges are stored in `results/`. Of the blind solves only the grades are, not the solutions. The first
command fetches the Python packages and two public Docker images. The study of Section 5.1 downloads its data again, and
the last steps also need pandoc and LaTeX.

```
scripts/bootstrap.sh                        # environment, Docker images and a test of the sandbox
swefork validate --all --isolated --write   # the gates, every probe in a container of its own
swefork controls --all --write              # the scripted agents
swefork mutation --all --write              # small changes of the reference solutions
python -m swefork.traces all                # the study of public conversations
swefork analyze                             # grades all stored turns again and computes every number
swefork paper                               # draws the figures, writes tables, quotes and numbers
swefork verify-claims                       # compares the numbers of this paper with the results
```

With a key for a free project, `scripts/collect.sh` plays a plan like ours. `swefork play` runs an agent of one's own on
any family and grades it (`docs/OWN_AGENT.md`).

## Appendix D. Changes After the Start

This is what we changed after the first request of the experiment. The plan itself, the tasks, their checks and the
messages have stayed as they were.

- *New counts.* They describe the data, and no verdict and no test depends on them: how often the place that the user
  had shown is right although the correction failed, how often an agent destroys unfinished work of the user, how often
  a turn ends at a limit, what the Gemma models write about the rule while they build the new feature, how often the
  user is satisfied although a new fault has just been made, why turns with the exception fail, how often replaced
  behavior counts as gone although nothing answered, and the order fork without the checks that need the small addition.
  We thought of the first four only when we had seen the first turns. We also list every single pair and say when the
  turns were played.
- *Corrections.* The ends of the intervals are now exact. Before, they could be wrong by one in the last digit that we
  print. If the files of a turn cannot be taken over, later turns are now compared with the files from which they really
  started. Questions to the user are counted only in turns that are scored. And the search for leaks covers all
  families, also those that are left out.
- *The program that plays the turns.* It now sends more requests to the Gemma models, which may read only so many tokens
  a minute. Before, it counted the tokens of the last minute, whenever that began. On January 1, we stopped the
  collection for some minutes and measured how the service counts: in fixed minutes, which begin at another second for
  each model, and with a first estimate that is lower than the real number. The new program uses this, so the two models
  play more turns a day. Only the moment of a request changes, and nothing in what a model is told or in how a turn is
  played. For this case the plan says that turns from before and after count alike. What the models had done until then
  was no reason for the change. The new version also has corrections for rare cases: it halts if an answer does not name
  its model, it does not follow redirects to other addresses, and it understands quota messages that do not name a
  quota.
- *Two gates.* E7 and E8 have become stricter, and all families have passed them again (Section 5.3).
- *The second look* (Section 6.4). A family with too few faultless submissions in one round now gets the rest in a later
  one, as the plan asks. And if a value is missing, the judges now see the error that came instead. No case had been
  judged before these two changes.
