# Stockroom

We sell medical supplies and have two warehouses, north and south. This package plans the work in them. Every night our
old system writes a JSON file with the stock, and from there on we use Python (3.12, nothing to install):

    from stockroom.loading import load_warehouses
    from stockroom.report import stock_report

    warehouses = load_warehouses("data/stock.json")
    print(stock_report(warehouses["north"]))

What we work with:

- `warehouse.py`: one warehouse with its items, their shelves and its reservations
- `items.py`: an item with its pack size and its minimum. The SKU is our short code for it.
- `reservations.py`: what customers have reserved. Released reservations stay in the book, so we can look them up.
- `loading.py`: reads the JSON file

What we get out of it:

- `report.py`: text for the morning meeting
- `status.py`: one word per item for the page where customers order
- `counting.py`: list for counting the shelves by hand
- `reorder.py`: packs to order from our suppliers
- `labels.py`: labels for the shelves

Run the tests with `python -m unittest`.
