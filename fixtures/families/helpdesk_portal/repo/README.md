# Helpdesk

Small ticket system for the support team. Python 3.12, no dependencies.

- `helpdesk/models.py`: customers, tickets and messages
- `helpdesk/store.py`: keeps everything in memory, can load a JSON file
- `helpdesk/listing.py`: the customer's start page, one line per ticket
- `helpdesk/search.py`: the search box on the customer's start page
- `helpdesk/export.py`: CSV file for the monthly staff report
- `helpdesk/cli.py`: try things out with `python -m helpdesk.cli data/sample.json list c1`

Run the tests with `python -m unittest`.

The CSV file is read by a spreadsheet that expects commas between the columns.
