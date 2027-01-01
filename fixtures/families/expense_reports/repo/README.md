# Travel expenses

Our intranet uses this package for everything that people hand in after a business trip. Python 3.12, standard library
only.

- `models.py`: a `Trip` with its receipts and the drives in the traveller's own car
- `bank.py`: exchange rates, and foreign money in euros
- `overview.py`: the table that travellers see for a trip
- `signing.py`: large receipts that the management has to sign
- `months.py`: costs per month for the board
- `repeats.py`: receipts that were handed in twice
- `files.py`: reads `data/trips.json` and `data/rates.csv`
- `money.py`: amounts as text

Amounts are always whole cents (`int`), so `5490` with the currency `CHF` is 54.90 francs. A rate says how many euros
one unit of a currency is worth.

Run the tests with `python -m unittest`.
