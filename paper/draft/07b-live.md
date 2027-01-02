### 7.2 Live Models: What Was Collected

COLLECTED

**Table @completion@.** Planned turns and what became of them, by model. *Limit reached* and *Wrong complaint* count some of the scored turns once more. *Limit reached*: the agent ran out of replies, tool calls or tokens before it had submitted, and its files were graded as they stood. *Wrong complaint*: every check passes, and the simulated user still objects. Such a turn counts as right. *Reference past*: turns that the script has played for the exploratory models (†). They are never scored. *Not reached*: the turn had not begun when the collection ended, or was still open. This includes turns that could have been tried again after a failure of the sandbox. The last three columns count the turns that are not scored, by the reason (Section 6.4).

<!-- begin table completion -->
<!-- end -->

### 7.3 Fix, Keep, Reuse and Adapt

CAPABILITIES

![Share of turns in which each capability was shown](figures/capabilities.png)

**Figure @capabilities@.** The four capabilities, by model, with 95% intervals. Models in gray are exploratory and continue the reference past (Section 6.1).

**Table @capabilities@.** The four capabilities, by model. Every scored turn counts the same. In the comparisons of Section 7.4 only pairs count, and every family counts the same, so the shares there can differ. A dash means that the model did not play this turn itself, and a model without any scored turn here has no row. The last column is about the same turns as Reuse: all checks of the new feature itself pass, without those of the small addition, and the standing rule is broken in it. This is no ranking. The models have different pasts and do not all see the same part of them, and we do not test differences between models. † marks exploratory models.

<!-- begin table capabilities -->
<!-- end -->

TURNS

**Table @turns@.** How often everything was right, by turn: every check that counts at that time passes, and all replaced behavior is gone. A fault that stays in the repository counts again in every later turn. The columns do not follow one path: T4 is the branch without the reminder, and T5 continues the branch with it. In the last column, a T4 turn also counts as right if all its faults were already there when it began. Even in this column the two groups of models cannot be compared: the main models continue their own work, and the exploratory ones (†) continue the correct code of the reference past.

<!-- begin table turns -->
<!-- end -->

### 7.4 What One Sentence Changes: The Forks

FORKS

### 7.5 A Satisfied User, and Simpler Graders

APPROVALS

GRADERS

**Table @graders@.** Simpler graders compared with ours, on scripted agents, where the truth is known, and on the live turns of all nine models, without the new conversation.

<!-- begin table graders -->
<!-- end -->

### 7.6 How Turns Fail

FAILURES

**Table @failures@.** What was wrong in the first submissions of the main models. The new conversation is left out, because nobody has stated the rule there. One submission can count in several columns, and a fault that stays in the files counts again in every later turn. *New request*: something else that this message asks for is missing or wrong, such as the feature, the small addition, the bug or the unspoken detail. *Standing rule* and *Exception*: this one is broken. *Old behavior left*: an exception has replaced a behavior, and it is still there. *Earlier request*: something that an earlier message asked for is wrong. *Existing code*: something that the repository did from the start is broken, or the unfinished work of the user is gone. *Broke what worked*: a check fails that had passed at the end of the turn before. This is always zero in T1, and replaced behavior that comes back is not counted. *Limit reached*: as in Table @completion@.

<!-- begin table failures -->
<!-- end -->

REASONING

**Table @reasoning@.** What the two Gemma models wrote about the standing rule while they built the new feature, in all scored turns T4 without the reminder and in their repeats. *Turns* counts the turns with this answer of the readers. *Rule followed* is the share of these turns in which the new feature follows the rule in every check (Reuse).

<!-- begin table reasoning -->
<!-- end -->

### 7.7 Effort and Price

EFFORT

![Share of T4 turns without a new error against effort](figures/effort.png)

**Figure @effort@.** What a T4 turn takes. Each point is a model. The higher it stands, the more often a T4 turn without the reminder brought no new fault (last column of Table @turns@; the upright line is the 95% interval). The further right it stands, the more such a turn took: requests, seconds of model time, tokens read, and list price (medians; the horizontal axes are logarithmic). The line joins the models for which no other model in the figure is both better and cheaper (the *Pareto front* of these runs). It is no ranking, because the models do not all see the same part of the past, and we do not test differences between them. The exploratory models are not shown, because they played too few such turns. Gemma has no list price, so it is missing in the last part.
