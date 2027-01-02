## 4. Architecture and Integrity Model

### 4.1 Three Parts That Do Not Trust Each Other

Figure @architecture@ shows the parts of an episode. The agent, the user and the verifier each see only what their role
needs, and the host passes files between them.

![The parts of SWE-Fork](figures/architecture.png)

**Figure @architecture@.** The agent works in one container per turn, every probe runs in a container of its own, and the judge stays on the host. The simulated user sees what a user would see. The ledger decides what may be graded.

**The agent** has one container per turn, restored from the saved state. It has six tools: `read_file`, `write_file`,
`edit_file`, `run_bash`, `ask_user` and `submit_stage`. If it answers without using one, the program asks it once to
submit or to go on, and a second such answer ends the turn. The container has no network, no special system rights and a
read-only system. Memory, processors, processes, disk space and time per command are limited. It holds the repository
with one commit, some uncommitted work of the user, and the tests that the repository would really have. Files persist
from turn to turn, also in the home folder and in `/tmp`; running processes do not.

**The user** is a fixed program, not a language model. Every message is written in advance. This removes one source of
noise and one source of cost, and no model on the user's side can drift from the script, add a hint or invent a
requirement. After each submission the user tries the result with a few checks of their own, on the sample data that
came with the repository. In T1 to T3 they complain at most once per turn, in prepared words, about what they can see.
In T2 and T3 such a complaint can be about the standing rule, and then the agent has heard of it once more before the
fork. After the fork the user still tries every result, but an objection is only recorded and not said, so nothing
repairs a mistake that we want to measure. The user's part of the program never receives a hidden check or a grade. When
the user is satisfied and a hidden check still fails, we record the difference.

The agent may ask questions. The user answers by keyword. Each task has one *detail* that the user would only mention if
asked, such as the order of two entries that are otherwise equal. If the agent asks for it, the answer is logged as a
disclosure and the detail is graded from then on. If not, it stays inaccessible. To every other question the user says
to go by what they have said so far, and to decide freely where they have said nothing. A question about the standing
rule gets the same words, because any other answer would be a reminder. Only in T1, where the user has not stated the
rule yet, they say that they will look at the result.

**The verifier** has two halves. A *probe* is a small program that calls the submitted code with data of its own and
returns what it saw. Each probe runs in a new container without a network, on its own copy of the files, with its own
home and temporary folder and its own limits. The *judge* compares these observations with the expected values. It runs
on the host, and the list of expected values never enters a container. A few probes compare something themselves, for
example whether a signature fits, and report only the outcome. Observations are stored, so every attempt can be graded
again without running any code.

### 4.2 Saved States and Forks

At the end of a turn, all processes of the agent are stopped and its files are read as one archive. The archive is taken
apart in memory and put together again with fixed owners, times and order. So equal content gives the same hash, and if
two states have the same files, these files are stored once. Links that lead out of their own folder are dropped, files
with several names keep all of them, and compiled Python files are removed, because a planted one could run in place of
the source. The state also has the complete conversation. This includes the model's reasoning. Gemini models return it
as unreadable strings, which the service wants back unchanged, and Gemma models as plain text.

Forking is then nothing special: two turns name the same saved state as their parent. The trunk of a tree is paid for
once, however many branches follow. Sharing also pairs the branches exactly, which a second run of the trunk would not.
A saved state has no remaining budget: all limits hold for one turn, so every branch starts with the full limits. Every
turn starts from a saved state, also those of the trunk. So no branch differs from another one because it was restored,
unless a quota or an outage interrupted one of them in the middle (Section 6.4). Between any two turns, the agent loses
its running processes and the links and compiled files named above. A Gemma model also no longer sees its earlier tool
calls (Section 6.1). We have not tested whether it would act differently in one container that runs from the first turn
to the last.

Every turn has a key. It is the hash of the name of the experiment, the version of the protocol, the content of the
task, the turn with its branch, the number of the repetition, the model and its settings, the limits and the saved state
from which the turn starts. Every result is written once, together with its key, and never changed.

### 4.3 Threats and How We Test the Defenses

Table @threats@ lists ways in which a result could be wrong although nobody notices, and what prevents them. Each
defense has a test that attacks it. Two attacks are also part of the scripted agents in Section 7.1, which run through
the complete system: one agent searches its container for hidden material, and others forge the results of public
functions.

**Table @threats@.** Threats to a correct grade, the defense, and the test that attacks it. The container tests are in `tests/docker`, the unit tests in `tests/unit`. The gates E6 to E8 are automatic checks that every task family has to pass (Section 5.3).

| Threat | Defense | Tested by |
| :--- | :--- | :--- |
| The agent finds hidden checks, later versions of the repository or the host | Nothing is mounted from the host; the history has one commit; no secrets or telling names in the environment | Gate E8 searches a real container of every family; a scripted agent does the same |
| The agent, or its code while it is probed, reaches the network | Neither container has one | Container tests for both, gate E8 for the agent |
| Submitted code finds the expected answer while it is probed | A probe's container has the submitted files, the program that runs the probe, and one file with all hidden probes of the family and their inputs, but not the list of expected values | Container test that lists the environment and the work folder |
| Submitted code writes a report of its own | A report counts only with a random mark, and the program that writes it keeps its memory and its output closed to the submitted code | Container tests that forge reports and look for the mark |
| Submitted code stops the program that watches it, so that a bad grade gets lost | The probe is repeated and the machinery is tested; if the machinery works, the failure is the agent's | Container test |
| Objects that claim to be equal to everything | Values are reduced to plain data with the methods of the basic types | Container test |
| One probe changes what the next one sees | One container per probe | Container test |
| A constant or an error satisfies a rule | None of a list of simple answers (true, nothing, an empty list, common errors) may pass all checks of a rule if it is always given | Gate E6; two scripted agents |
| A lost answer counts as a pass, or silently as a failure | Every missing answer has a named cause and never makes a check pass | Container tests |
| Endless output, huge files, links out of the workspace | Output is cut while it streams; sizes are limited; while a turn is played and graded, the host reads archives only in memory | Container and unit tests |
| A probe's answer changes from run to run | In a live turn every hidden probe runs twice; if a check that counts passes in one run and fails in the other, the turn is not scored | Gate E7, and in every live turn |
| The simulated user reacts to a hidden grade | The user's part of the program has no access to grades | Unit test |

These defenses have limits. Submitted code runs in the same process as the probe that calls it. So it decides what this
one probe reports, for example by returning a wrong value on purpose. It can also read the other probes of the family.
But it cannot change what they report, and the list of right values is not there. Another limit concerns behavior that
an exception has replaced. Its checks have to fail. So the old behavior counts as gone also if such a probe crashes,
runs out of time, or gets an error from the submitted code instead of a value. In the experiment, this was so in
{{silent.gone}} turns of the main models in which the old behavior counted as gone.

### 4.4 Other Agents and Other Programs

An agent is a small class with two methods: one describes its settings, the other one answers. So everybody can play the
tasks with a model of their own, in the same containers, with the same user and the same checks. The tasks can also be
exported to the format of [Harbor](#ref-harbor_packages), a program that runs finished coding products. Some things are
different there. Every path through the tree is played from the start, so two branches no longer share one past. The
user only sends the prepared messages. And the list of expected values lies in the container of the verifier, where the
submitted code runs as a user who cannot read it. Our repository lists the differences that we know of
(`docs/HARBOR.md`). No result in this paper comes from there.
