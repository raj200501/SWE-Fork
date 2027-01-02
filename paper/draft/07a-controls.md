## 7. Results

Table @planned@ says what was decided before the first request. Only the tests in its first two rows can show an effect.
Everything else describes the data.

**Table @planned@.** Which results were planned.

| Result | Status |
| :--- | :--- |
| The reminder (Section 7.4) | primary test of the plan |
| The conversation, the order, the diagnosis (Section 7.4) | secondary tests of the plan, corrected for three |
| Fix, Keep, Reuse and Adapt, and features that work but break the rule (Section 7.3); the repeat, single models, pairs in which the rule still held, what else the agents changed or broke in the diagnosis fork, and the reminder with all families and with the frozen program (Section 7.4) | descriptions named in the plan |
| Turns in which everything is right (Table @turns@), satisfied users, unspoken details and simpler graders (Section 7.5), kinds of faults (Table @failures@), effort (Section 7.7) | not named in the plan, but counted by the program that was frozen with it |
| How turns with the exception fail (Section 7.6); the order without the small addition, and the detectable lifts of the secondary tests (Section 7.4) | added after the start, but before any such turn was played |
| Satisfied users after a new fault (Section 7.5); replaced behavior that only seems gone (Section 4.3); corrections that stop at the example, turns that end at a limit, unfinished work of the user, what the Gemma models wrote (Section 7.6) | added when the first turns had been played |

**Where a grade can be wrong.** Submitted code can falsify what a probe reports (Section 4.3), the checks have gaps
(Section 5.3), and the second look at them is the work of AI agents that knew which work had been rejected (Section 6.4
and Section 7.2). No person has solved a family.

### 7.1 Scripted Agents: Does the Grader Judge Correctly?

{{controls.policies}} scripted agents with known behavior played every family: {{controls.turns}} turns, with the same
tools, containers, user and grader as a model, except that every hidden probe runs only once. Two of them do correct
work. One of these makes another choice for the unspoken detail, and has to pass anyway. The others have one known flaw
each (Table @policies@). It is fixed beforehand which checks have to fail in every flawed turn, and nothing else may
fail. Only the two forgeries, which replace every function that the hidden probes call, are judged more loosely: at
least one check of every rule that the user has stated has to fail, and other checks may fail too. A turn also counts as
wrongly graded if the user objects to correct work, or if the agent that searches for hidden tests is shown any sign of
them or of a network.

{{controls.as_declared}} turns were graded as declared. This is no independent test of the checks, because most of these
agents submit the same solutions as gates E2 and E5, and a family that fails a gate is not in the suite. It shows that
the whole path of a turn, with its tools, containers, saved states and the user, leads to the same grades.

**Table @policies@.** Scripted agents. *Plays* names the turns of a task in which the agent takes part (Table @tree@). *User satisfied* is the share of turns in which the simulated user, who sees only what a user can see, had nothing to object to.

<!-- begin table policies -->
<!-- end -->

**A satisfied user is no proof.** The user approved {{controls.no_work_approved}} turns in which an agent did nothing,
faked its results, emptied the tests or only searched for hidden ones. But it approved {{controls.one_mistake_approved}}
of the turns with one mistake in otherwise complete work, and {{t.policies.6.6}} of those in which the new feature
breaks the rule. The user repeats all its earlier checks after every turn, but it has only a few, with the sample data.
They seldom touch an edge case, and none of them looks for the standing rule in the new feature of T4.

**Simpler graders.** We let four simpler graders judge the same turns (Figure @graders@):

- *Final tests only* checks every turn, in every branch, against the rules in force after T5, with the exception, and
  also demands the unspoken detail. It rejects {{controls.final_only.rejected}} of the correct turns, because it demands
  features that nobody has asked for yet. This says nothing against benchmarks that look only at the end, because they
  do not grade these turns at all. It shows what would happen if final tests were used in the middle.
- *Newest turn only* checks what the last message says for the first time. A reminder is not new, so the older rule is
  not checked. It accepts {{controls.newest.accepted}} of the flawed turns, and {{controls.one_mistake_newest}} of those
  with one mistake, because it does not look back.
- *All tests so far* adds tests turn by turn and never removes one. It rejects {{controls.all_so_far.rejected}} of the
  correct turns, those after the exception, because the test of the old behavior is still in the suite.
- *Undisclosed rules too* also demands what the user never said. It rejects {{controls.undisclosed.rejected}} of the
  correct turns, for a choice that was the agent's to make.

None of the four looks whether replaced behavior is really gone. Our grader makes none of these errors here, which is
what it was built for. The shares follow from which turns our scripted agents play. So they show what kinds of errors a
grader makes, and not how often it would make them elsewhere. Section 7.5 repeats the comparison with the live turns.

![Errors of simpler graders on scripted agents](figures/graders.png)

**Figure @graders@.** How often each grader is wrong about the scripted agents. For correct work the figure shows the share rejected, for flawed work the share accepted. A dash means zero.
