"""The user looks at the shop with the products and orders from data/."""


def sample():
    return load("shop.files").load_catalog(WORKSPACE + "/data/products.csv")


def sample_orders():
    return load("shop.files").load_orders(WORKSPACE + "/data/orders.csv")


def names(cards):
    return [card["name"] for card in cards]


def search(words, **paging):
    seen = load("shop.search").search_page(sample(), words, **paging)
    return {"total": seen["total"], "pages": seen.get("pages"), "cards": names(seen["cards"])}


def recommended(sku):
    return load("shop.recommend").also_bought(sample(), sample_orders(), sku)


def two_packs():
    cart = load("shop.cart").Cart(sample())
    cart.add("PAP-01", 2)
    return f"{cart.totals().shipping:.2f}"


PROBES = {
    "search_paper": lambda: search("paper"),
    "search_example": lambda: search("a5 notebook"),
    "search_ink": lambda: search("ink"),
    "second_page": lambda: search("pen", page=2, per_page=2),
    "article_number": lambda: search("pap-03"),
    "for_notebook": lambda: names(recommended("PAP-03")),
    "for_fountain_pen": lambda: {card["name"]: card.get("badge") for card in recommended("PEN-01")},
    "two_packs": two_packs,
}
