# The numbers of the paper, counted a second time

`swefork verify-claims` shows that the paper prints what the result files say. It cannot show that our analysis counts
the right thing. So we let others count again. The programs in this folder start from the raw records in `results/` and
the tasks in `fixtures/families`, and `check.py` compares what they find with what the paper prints:

```bash
python3 recount/check.py
```

It needs Python 3.12 and nothing else, no installation and no Docker. It prints every number that differs and ends with
an error if there is one. Only the smallest detectable differences may differ by up to 4 points, because both sides
find them by simulation.

| Program | Sections of the paper | Written by |
|---|---|---|
| `outcomes.py` | 7.2, 7.3, 7.4, 7.6, Appendix B: what the models did, the forks, the tests | a recounter |
| `users.py` | 7.5, 7.7, 9, Appendix G and parts of 6, 7.2 and 7.6: the simulated user, effort, the service, growth | a recounter |
| `suite.py` | 5.2, 5.3, 5.4, 7.1, Appendix A: tasks, mutation test, blind solves, scripted agents | a recounter |
| `traces.py` | 5.1, Appendix F: public conversations | a recounter |
| `later.py` | what came into the paper after the recount | the author of the analysis |

## How it was made

Four AI agents, one for each of the first four programs, had no part in the analysis. They got the text of the paper with
invented numbers, the frozen plan, [docs/AUTHORING.md](../docs/AUTHORING.md) and a description of the files. Each wrote a
program from these words alone. Only then could they open our code and our numbers. They compared both programs on the
records that existed on January 1, 2027, and on a complete set of invented ones, and had to find the cause of every
difference. Their [instructions](../docs/INSTRUCTIONS.md#recounters) are public.

Later we made small changes for this folder: the support for the invented records is gone, the four programs have one
common entry point, and some numbers that are new in the paper were added. Lines with `corrected:` mark places where a
recounter had misread something and noticed it in the comparison.

## What it found

These errors in our code are corrected. The first two would have changed results in the paper.

- A failed exception counted as spread to another place even if that place had been wrong before. (Section 7.6)
- "Where the user had shown a place" also counted turns in which the user had shown none. (Section 7.6)
- Ends of intervals were searched on a grid, which moved them by up to 0.01 points. (Section 6)
- The stored bytes were divided by too few turns as soon as a family is left out. (Appendix G)
- Questions of the agents were also counted in turns that are not scored. (Section 7.5)
- "The user was satisfied" mixed two gradings of the blind solves. (Section 5.4)
- If the last files of a turn could not be used, later turns were not compared with the files that they started from. This
  had not happened yet. (Section 6)
- Five small errors in reading the public conversations, which [docs/TRACE_FUNNEL.md](../docs/TRACE_FUNNEL.md) lists.

They also found sentences that could be read in more than one way. We reworded those.

## What it cannot show

- The recounters are agents of the same kind as the author. They can misread the same sentence in the same way.
- Nothing is run again. Which checks failed in the control runs, in the mutation test and in the blind solves, and
  whether the simulated user was satisfied there, is taken from the records. For the live turns, everything that a probe
  reported is judged anew.
- Judgments stay judgments: the labels of messages, the second look and the reading of the reasoning are only counted.
- `traces.py` uses the lists of expressions in `src/swefork/traces`, because they are part of the definition. It counts
  everything about the conversations themselves only if the downloads are there (about 4.5 GB, and a few minutes):

```bash
.venv/bin/python -m swefork.traces all --work var/traces
```

```bash
.venv/bin/python recount/check.py --traces var/traces
```

- Numbers quoted from other papers are not counted, nor are those that need the code of the frozen plan
  (`scripts/analyze_at_freeze.sh`), the downloads of our search for earlier work (`scripts/literature_search.py`) or the
  sizes of files that were never downloaded. `check.py` says how many these are.
