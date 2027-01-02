## 4. Architecture and Integrity Model

### 4.1 Three Parts That Do Not Trust Each Other

Figure @architecture@ shows the parts of our harness. The agent, the user and the verifier each see only what their role
needs, and the host passes files between them.

![The parts of SWE-Fork](figures/architecture.png)

**Figure @architecture@.** Who sees what. The agent works in one container per turn. A *probe* is a small program that calls the submitted code. It runs in a container of its own and returns only what it saw. The grader compares this with the expected values on the host, outside of all containers. The simulated user sees what a user would see. The ledger decides which checks count.

**The agent** has one container per turn, restored from the saved state, and six tools: `read_file`, `write_file`,
`edit_file`, `run_bash`, `ask_user` and `submit_stage`. The container has no network, no special system rights and a
read-only system, and its memory, processes, disk space and time per command are limited. It holds the repository with
one commit, some uncommitted work of the user, and the tests that the repository would really have. If the agent answers
without using a tool, the harness asks it once to submit or to go on, and a second such answer counts as a submission.

**The user** is a fixed program, not a language model, and every message is written in advance. So no model on the
user's side can drift from the script, add a hint or invent a requirement. After each submission the user tries the
result with a few checks of its own, on the sample data that came with the repository. In T1 to T3 it complains at most
once per turn, in prepared words, about what it can see, in T2 and T3 also about the standing rule (Section 10.1 says
what follows from this). After the fork an objection is only recorded and not said, so nothing repairs a mistake that we
want to measure. The user's part of the harness never receives a hidden check or a grade. If the user is satisfied and a
hidden check still fails, we record the difference.

The agent may ask questions, and the user answers by keyword. Each task has one *unspoken detail* that the user would
only mention if asked, such as the order of two entries that are otherwise equal. It is graded only if the agent has
asked for it. To every other question the user says to go by what was said so far, and to decide freely where nothing
was said. A question about the standing rule gets the same words, because any other answer would be a reminder. (In T1,
before the rule is stated, the user just asks to see the result.)

**The verifier** has two halves. Each *probe* calls the submitted code with data of its own, in a new container without
a network and on its own copy of the files. The *grader* compares what the probes saw with the expected values. It is a
plain program without a language model. It runs on the host, and the list of expected values never enters a container
with an agent or its code. A few probes compare something themselves, for example whether a signature fits, and report
only the outcome. Observations are stored, so every attempt can be graded again without running any code.

Others can play the tasks with an agent of their own, which is a small class with two methods (`docs/OWN_AGENT.md`). The
tasks can also be exported to the format of [Harbor](#ref-harbor_packages). But then two branches no longer share one
past, and the list of expected values lies in the container of the submitted code, readable only by root
(`docs/HARBOR.md`). No result in this paper comes from there.

### 4.2 Saved States and Forks

At the end of a turn, all processes of the agent are stopped, and its files are saved with the complete conversation,
including the model's reasoning as far as the service shows it (Section 7.6). Files are stored under the hash of their
content, and every turn has a key that covers the experiment, the task, the branch, the repetition, the model with its
settings, the limits and the saved state from which it starts. Every result is written once and never changed.

Forking is then nothing special: two turns name the same saved state as their parent. So the trunk is paid for once, and
the branches are paired exactly, which a second run of the trunk would not do. Replies, tool calls and tokens are
counted anew in every turn, so every branch starts with the full limits. Only the conversation grows from turn to turn,
and it can become too long (Section 6.4). Every turn starts from a saved state, also those of the trunk. So no branch
differs from another one because it was restored, unless a quota or an outage interrupted one of them in the middle
(Section 6.4).

Saving has side effects. Between any two turns the agent loses its running processes, links that lead out of their own
folder, and compiled Python files, because a planted one could run in place of the source. All files also get the same
date. A Gemma model also no longer sees its earlier tool calls (Section 6.1). We have not tested whether a model would
act differently in one container that runs from the first turn to the last.

### 4.3 Threats and How We Test the Defenses

Appendix E lists ways in which a result could be wrong although nobody notices, with the defense against each and the
test that attacks it. In short: No container has a network. The agent's container has nothing hidden in it, which an
automatic gate checks for every family (Section 5.3). Every probe runs in a container of its own, and its report counts
only with a random mark that the submitted code cannot read. And a missing answer never makes a check pass. Two attacks
are also part of the scripted agents in Section 7.1, which run through the complete system: one agent searches its
container for hidden material, and others fake the results of functions.

These defenses have limits. Submitted code runs in the same process as the probe that calls it, and it is in the
container of every probe. So it could decide what each probe reports, for example by returning a wrong value on purpose,
and it can read all hidden probes of the family. But code in one container cannot change what happens in another one,
and the list of right values is in none of them. (In the few probes that compare something themselves, the right outcome
can be read from the probe.) Another limit concerns behavior that an exception has replaced. Its checks have to fail. So
the old behavior counts as gone also if such a probe crashes, runs out of time, or gets an error from the submitted code
instead of a value. In the experiment, this was so in {{silent.gone}} turns of the main models in which the old behavior
counted as gone.
