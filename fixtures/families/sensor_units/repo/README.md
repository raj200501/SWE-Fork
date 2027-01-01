# Fieldlog

Keeps the readings of our measuring stations and shows them to the people who work there.
Python 3.12, no dependencies.

| Module | What it does |
|---|---|
| `models.py` | sites, contacts, sensors and readings |
| `log.py` | keeps everything in memory, can read a JSON file |
| `units.py` | converts units, and understands times such as `15min` |
| `board.py` | newest values, for the screen at a site |
| `chart.py` | one day of a sensor, for the chart library |
| `week.py` | daily means of one week |
| `gaps.py` | times without readings, for our technicians |
| `export.py` | CSV file for the lab |

Temperatures are in C or F and levels in m or ft, depending on who made the sensor. Readings and
limits are kept in the unit of the sensor. Each site has a preferred unit for temperatures and one
for levels.

    python -m fieldlog data/sample.json latest mill
    python -m unittest
