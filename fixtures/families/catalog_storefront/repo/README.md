# Stationery shop

The catalog and the cart behind our online shop. Python 3.12, no dependencies. The website
calls these functions and puts what they return into its templates.

- `shop/models.py`: products and orders
- `shop/catalog.py`: all our products, in memory
- `shop/files.py`: reads the two files in `data/`
- `shop/money.py`: prices and rounding
- `shop/cards.py`: what a product looks like in a list
- `shop/home.py`: front page
- `shop/pages.py`: product page, category page and menu
- `shop/cart.py`: the shopping cart
- `shop/report.py`: numbers for ourselves, not for the website

Good to know:

- Products are never deleted, because old orders point to them.
- Half a cent is rounded down, in the shopper's favour.
- A parcel costs 4.90. When the goods come to 50.00 or more, it is free.

Run the tests with `python -m unittest`.
