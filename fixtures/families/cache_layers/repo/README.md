# Cachebox

The cache behind the pages of our online handbook. Python 3.12, standard library only.

There are two layers. Memory is fast, but it is empty after a restart. The slow store stands in for a table in
our database and keeps its entries. `TieredCache` asks memory first and the slow store second.

| Module | What it does |
|---|---|
| `request.py` | says who is asking |
| `entry.py` | a cached value and the time when it was stored |
| `memory.py`, `slowstore.py` | the two layers |
| `tiered.py` | `TieredCache`, both layers together |
| `pages.py` | finished pages, good for one day |
| `warmup.py` | renders pages ahead of a release |
| `recent.py` | the list "Continue reading" on the start page |
| `report.py` | numbers for the status page |
| `replay.py` | plays recorded visits: `python -m cachebox.replay data/visits.json` |

Run the tests with `python -m unittest`.
