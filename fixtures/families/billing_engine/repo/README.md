# Billing

Billing for a small web hosting company. Python 3.12, nothing to install.

All amounts are whole cents. `net` is always without tax, and `total` is what the customer pays, with tax. Tax is 25 percent.

| Module | What it does |
|---|---|
| `billing/book.py` | the book: customers, plans, subscriptions, open items and receipts |
| `billing/customers.py` | customers and when they have to pay |
| `billing/plans.py` | plans, and who has subscribed to them |
| `billing/records.py` | line items and receipts |
| `billing/charges.py` | bills a single thing right away |
| `billing/quotes.py` | what the first month of a plan would cost |
| `billing/summary.py` | the month in numbers, for our accountant |
| `billing/overdue.py` | unpaid receipts that are late |
| `billing/money.py` | amounts as text |

When we do some work for a customer, we note an item with `book.note(customer_id, item)`. It stays open until it is billed.

Have a look at the demo book:

    python -m billing.cli data/demo.toml quote kolar team 2
    python -m billing.cli data/demo.toml summary 2026 2
    python -m billing.cli data/demo.toml overdue 2026-03-10

The tests run with `python -m unittest`.
