# Records

Stores records for many tenants (companies that use our service) and answers requests about them. Python 3.12, no
dependencies. The web server lives in another repository and calls the functions in here.

Endpoints are the functions that take a `Caller`. A caller belongs to one tenant and never sees anything of another one.
Every endpoint returns a dict with a `status` as in HTTP, together with the data or an `error` code.

- `records/models.py`: callers and records
- `records/storage.py`: keeps all records in memory
- `records/responses.py`: what records and errors look like in a result
- `records/reading.py`: endpoints to get one record and to count records
- `records/labels.py`: endpoint for the labels on the start page
- `records/writing.py`: endpoints to update, delete and restore a record
- `records/changes.py`: what an update does to a record
- `records/matching.py`: finds records by the words in them
- `records/privacy.py`: takes the name of a person out of the records, started by our support team
- `records/importer.py`: loads records from a JSON file such as `data/sample.json`

Deleting a record only sets its `deleted_at`. An admin can restore it.

Run the tests with `python -m unittest`.
