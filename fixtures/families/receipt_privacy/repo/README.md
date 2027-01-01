# Receipts

Orders, mails and lists of a small homeware shop. It needs Python 3.12 and nothing else.

The website, the till and the nightly mail job call these functions directly:

- `receipts/mail.py`: the confirmation mail for a paid order
- `receipts/tracking.py`: the public page that says where an order is; the order number is enough to open it
- `receipts/pickup.py`: the list that our partner kiosks get every morning
- `receipts/report.py`: the monthly report for our own staff

`receipts/store.py` keeps orders and accounts in memory and can read a file like `data/orders.json`.

Amounts are whole cents and include tax. The normal tax rate is 20 percent, also for every line in a file that
names no rate. Gift vouchers are sold without tax.

Tests: `python -m unittest`
