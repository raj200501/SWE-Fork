## Appendix E. Threats and Defenses

Table @threats@ is the longer list behind Section 4.3. All tests that it names are in the repository.

**Table @threats@.** Ways in which a result could be wrong, and how we test the defenses.

| Threat | Defense | Tested by |
| :--- | :--- | :--- |
| The agent finds hidden checks, later versions of the repository or the host | Nothing is mounted from the host; the history has one commit; no secrets in the environment, and no names that give the benchmark away | Gate E8 searches a real container of every family; a scripted agent does the same |
| The agent, or its code while it is probed, reaches the network | Neither container has one | Container tests for both, gate E8 for the agent |
| Submitted code finds the expected answer while it is probed | A probe's container has the submitted files, the program that runs the probe, and one file with all hidden probes of the family and their inputs, but not the list of expected values | Container test that lists the environment and the work folder |
| Submitted code writes a report of its own | A report counts only with a random mark, and the program that writes it keeps its memory and its output closed to the submitted code | Container tests that forge reports and look for the mark |
| Submitted code stops the program that watches it, so that a bad grade gets lost | The probe is repeated and the machinery is tested; if the machinery works, the failure is the agent's | Container test |
| Objects that claim to be equal to everything | Values are reduced to plain data with the methods of the basic types. (This does not help in the few probes that compare something themselves, Section 4.1.) | Container test |
| A planted compiled file runs in place of the source | Compiled Python files are dropped whenever files are saved or probed | Unit and container tests |
| One probe changes what the next one sees | One container per probe | Container test |
| A constant or an error satisfies a rule | Code that always gives the same simple answer has to break the rules | Gate E6; two scripted agents |
| A lost answer counts as a pass, or silently as a failure | Every missing answer has a named cause and never makes a check pass | Container tests |
| Endless output, huge files, links out of the workspace | Output is cut while it streams; sizes are limited; while a turn is played and graded, the host reads archives only in memory | Container and unit tests |
| A probe's answer changes from run to run | In a live turn every hidden probe runs twice; if a check that counts passes in one run and fails in the other, the turn is not scored | Gate E7, and in every live turn |
| The simulated user reacts to a hidden grade | The user's part of the harness has no hidden checks, and the user reacts before they run | Unit test for the first part |
