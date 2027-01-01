Table @failures@ sorts the faults of the main models. [[...]]

**Unfinished work of the user.** In every family, one file holds changes that the user has neither finished nor
committed, and the first message asks the agent to leave this file alone. In {{lost.first}} of their first turns, the
main models destroyed these changes. Later messages do not mention the file again. Over all turns in which the work was
still there at the start, it was gone at the end of {{lost.turns}}. In {{lost.git}} of these cases the agent had used a
Git command that throws changes away, such as `git checkout` or `git restore`. [[One model is behind nearly all of these
cases: … | The simulated user has no check for this file, so they were satisfied with … of these turns.]] The check on
this file was part of the frozen plan, but we only decided to count it separately when we had seen the first turns. So
this is an observation, not a test.
