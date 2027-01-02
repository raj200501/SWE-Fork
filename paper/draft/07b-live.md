### 7.2 Live Models: What Was Collected

COLLECTED

Table @completion@ shows what became of every planned turn. A turn that was cut and never finished is not a failure of
the model, and is not counted as one.

**Table @completion@.** Planned turns and what became of them, by model. Turns of a reference past are played by a script and never scored. The two columns after *Scored* count some of these turns once more. *Limit reached*: the agent ran out of replies, tool calls or tokens before it had submitted, and its files were graded as they stood. *Wrong complaint*: every check passes, and the simulated user still objects. Such a turn counts as right. *Not reached*: the turn had not begun when the collection ended, or was still open, also after a failure of the sandbox that could have been tried again. † marks exploratory models, which continue such a past (Section 6.1).

<!-- begin table completion -->
<!-- end -->

### 7.3 Fix, Keep, Reuse and Adapt

CAPABILITIES

![Share of turns in which each capability was shown](figures/capabilities.png)

**Figure @capabilities@.** The four capabilities, by model, with 95% intervals. Models in gray are exploratory and continue the reference past (Section 6.1).

**Table @capabilities@.** The four capabilities, by model. Only first submissions count, and every scored turn counts the same. In Table @forks@ every family counts the same and only pairs count, so the shares there can differ. A dash means that the model did not play this turn itself, and a model without any scored turn here has no row. The last column is about the same turns as Reuse: all checks of the new feature itself pass, and the standing rule is broken in it. The small addition that the same message asks for does not count here. This is no ranking. The models have different pasts and do not all see the same part of them, and we do not test differences between models. † marks exploratory models.

<!-- begin table capabilities -->
<!-- end -->

TURNS

**Table @turns@.** Share of turns in which every check passes that is due at that time and all replaced behavior is gone. Faults that stay in the repository count again in every later turn. The columns do not follow one path: T4 is the branch without the reminder, and T5 continues the branch with it. In the last column, a T4 turn counts as right if nothing is wrong except what was already wrong when it began. This does not make the two groups of models comparable, because the main models continue their own work, and the exploratory ones (†) correct code and a tidy conversation.

<!-- begin table turns -->
<!-- end -->

### 7.4 What One Sentence Changes: The Forks

FORKS

![Difference between the two branches of each fork](figures/forks.png)

**Figure @forks@.** Difference between the two branches of each fork, in percentage points, with the 95% intervals of the test over families. Each heading names the second branch, minus the first. A value above zero means that the second branch did better. The numbers on the right count the pairs in which only the second branch succeeded (gained) or only the first (lost). A model without any pair in a comparison has no row there. The exploratory models are only in Table @forks@.

**Table @forks@.** Every comparison of two branches with the same past. Each heading names the second branch, minus the first. "First" and "Second" are the mean shares in these branches, with equal weight for every family, and "Lift" is the difference. "Gained / lost" counts pairs in which only the second or only the first branch succeeded. The first p-value speaks about these families, the second one and the interval about other families of this kind. So an interval can include zero although the first p-value is small. If all families show the same difference, the interval has no width, which is not certainty. With five families or fewer it goes from −100 to +100 points, because then the test over families can reject nothing. The p-values are not corrected for the number of comparisons. Only the reminder, for all main models together, is the primary test. The secondary tests are judged by the corrected values in the text. All other rows only describe the data, and among so many some p-values are small by chance. † marks exploratory models.

<!-- begin table forks -->
<!-- end -->

### 7.5 A Satisfied User, and Simpler Graders

APPROVALS

GRADERS

**Table @graders@.** Simpler graders compared with ours, on scripted agents, where the truth is known, and on the live turns of all nine models, without the new conversation.

<!-- begin table graders -->
<!-- end -->

### 7.6 How Turns Fail

FAILURES

**Table @failures@.** What was wrong in the first submissions of the main models. A submission can be wrong in several ways, and a fault that stays in the files counts again in every later turn. "New request" is what the user asked for in this turn, apart from the rule and the exception: features, additions, the bug, a detail. "Earlier request" is the same from earlier turns. "Existing code" includes the unfinished work of the user. "Broke what worked" compares with the end of the turn before, so it is always zero in T1. It leaves out replaced behavior that comes back. "Limit reached" counts the turns that have this name in Table @completion@ as well. The new conversation is left out, because nobody has stated the rule there.

<!-- begin table failures -->
<!-- end -->

REASONING

**Table @reasoning@.** What the two Gemma models wrote about the standing rule while they built the new feature, in all scored turns T4 whose message does not mention it. *Turns* counts the turns with this answer of the readers. *Rule followed* is the share of these turns in which the new feature follows the rule in every check (Reuse).

<!-- begin table reasoning -->
<!-- end -->

### 7.7 Effort, Time and Price

EFFORT

![Share of T4 turns without a new error against effort](figures/effort.png)

**Figure @effort@.** Share of T4 turns without the reminder in which nothing is wrong except what was already wrong before, against the requests, the seconds of model time, the tokens read and the list price of such a turn (medians). A line joins the models that no other model in the figure beats in both directions. Models with fewer than 20 such turns are not shown, so the exploratory ones are missing. The horizontal axes are logarithmic. Gemma has no list price, so it is missing in the last part.

**Table @effort@.** Median effort for one turn, by model. All finished turns count, also the few that are not scored, and with the work after a complaint. Requests are those that got a reply. Each one sends the conversation again, so the tokens read count it many times. Model seconds run from a request to its reply. List prices are what the same tokens would cost in the paid tier. Gemma has no paid tier. The main models played all turns, and the exploratory ones (†) only T4, so the two groups cannot be compared.

<!-- begin table effort -->
<!-- end -->

SERVICE

**Table @service@.** Requests to the service, by model, during the whole experiment. *Temporary failures* are mostly replies that the service is overloaded. Requests over the quota of a minute were sent again later, and those over the quota of a day stopped the model until the next one. Seconds per reply are the median, and the list price is that of the answered requests. *Billed* is not measured: answers do not say what is billed, and a project on the free tier gets no bill (Section 6.5). Gemma has no list price. † marks exploratory models.

<!-- begin table service -->
<!-- end -->
