# Working draft of the paper

This text was written while the experiment was running, when only its first turns had been played.

- `{{name}}` stands for a number that `swefork paper` takes from `results/`.
- `[[double brackets]]` mark places that wait for the final analysis, after January 4, 2027. Where the plan
  (`configs/experiments/pilot-v1.json`) decides how a result is worded, they list the wording for every outcome, and
  `outcome.py` chooses among them.
- `python3 assemble.py report.md` joins the parts. With the root of the repository as a second argument, it also puts
  in the sentences that `outcome.py` chooses, and `readme.md` takes the place of the section "Status" in `README.md`.

The folder goes away when `paper/report.md` is finished.
