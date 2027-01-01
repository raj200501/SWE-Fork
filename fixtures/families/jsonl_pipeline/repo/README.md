# ingestkit

Collects records in one table and reports on them. We use it for the street trees of our city.
Python 3.12, no dependencies.

- `ingestkit/schema.py`: which fields a record has, read from a file such as `data/trees.schema.json`
- `ingestkit/table.py`: a table with its records, and with a note about everything that did not get in
- `ingestkit/manual.py`: records that somebody types in at the office
- `ingestkit/corrections.py`: new values for records that are in the table already
- `ingestkit/jsonlines.py`: reads files with one JSON object per line
- `ingestkit/stats.py`: numbers about one column
- `ingestkit/report.py`: the text that goes out at the end of every month
- `ingestkit/layout.py`: helpers for text output

`data/trees.jsonl` comes from a phone that our field teams are trying out.

Run the tests with `python -m unittest`.
