## 7. Results

### 7.1 Scripted Agents: Does the Grader Judge Correctly?

{{controls.policies}} scripted agents with known behavior played every family: {{controls.turns}} turns. They did this
once before the plan was frozen, in a faster way, and once more for the numbers below, with the same tools, containers,
user and grader as a model. Two of them do correct work. One of these makes another choice for the detail that the user
has not mentioned, and has to pass anyway. The others have one known flaw each (Table @policies@). It is fixed
beforehand what has to fail in every flawed turn. For some flaws the author of the family has declared the exact checks,
for others they follow from the ledger, and nothing else may fail. Only the two forgeries are judged more loosely: at
least one check of every rule that the user has stated has to fail, and other checks may fail too.
{{controls.as_declared}} turns were graded as declared. This is no independent test of the checks, because most of these
agents submit the same solutions as gates E2 and E5, and a family that fails a gate is not in the suite. It shows that
the whole path of a turn, with its tools, containers, saved states and the user, leads to the same grades.

**Table @policies@.** Scripted agents. "User satisfied" is the share of turns in which the simulated user, who sees only what a user can see, had nothing to object.

<!-- begin table policies -->
<!-- end -->

The last column shows why a satisfied user is no proof. In {{controls.flawed_approved}} of the flawed turns the user
noticed nothing. Most flawed turns come from agents that do nothing or fake their results. There the user noticed
nothing in {{controls.no_work_approved}} turns. The other six agents do the work with one mistake, and with them it was
{{controls.one_mistake_approved}}. After every turn the user repeats all earlier checks, but has only a few of them,
with the sample data. These seldom touch an edge case, and none of them looks for the standing rule in the new feature
of T4.

The same turns show what a simpler grader would have done (Figure @graders@). We compare four: *final tests only* checks
every turn against the rules in force at the very end, and also demands the detail that the user never mentioned;
*newest turn only* checks what the last message asked for; *all tests so far* adds tests turn by turn and never removes
one; and *undisclosed rules too* also demands what the user never said. The first rejects
{{controls.final_only.rejected}} of the correct turns, because it demands features that nobody has asked for yet.
Benchmarks that look only at the end do not grade these turns at all. So this number does not say that they are wrong,
but what would happen if their tests were used in the middle. The second accepts {{controls.newest.accepted}} of the
flawed turns, and {{controls.one_mistake_newest}} of those with one mistake, because it does not look back. The third
rejects correct work after the exception, because the test of the old behavior is still in the suite. The fourth fails
agents for choices that were theirs to make. Our grader makes none of these errors here, which is what it was built for.
The live runs show how much the differences matter in practice (Section 7.5).

![Errors of simpler graders on scripted agents](figures/graders.png)

**Figure @graders@.** How often each grader is wrong about the scripted agents. For correct work the figure shows the share rejected, for flawed work the share accepted. A dash means zero.
