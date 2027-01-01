"""SWEFORK-CANARY-cb818f99-catalog_storefront

Every probe sets up a small kitchen shop, calls documented functions and reports what came back.
"""
from datetime import date
from decimal import Decimal

SOON = date(2036, 8, 4)  # Many years ahead, so that it lies in the future whenever this runs.
PASSED = date(2026, 8, 4)  # A delivery date counts as one even if the delivery is late.


def product(sku, name, stock=7, category="cooking", price="10.00", day=1, **more):
    """A product with plain defaults. ``day`` is the day in June on which it was added."""
    return load("shop.models").Product(sku=sku, name=name, category=category, price=Decimal(price), stock=stock,
                                       added=date(2026, 6, day), **more)


def shop(*products):
    return load("shop.catalog").Catalog(products)


def ordered(*contents):
    Order = load("shop.models").Order
    return [Order(number, date(2026, 7, number), dict(pieces)) for number, pieces in enumerate(contents, start=1)]


# What the functions return, without fields that a check does not ask for. ---------------------------

def page(report, *fields):
    """Some fields of a page. Of the cards only the SKUs, so that an extra field on a card does no harm."""
    if "value" not in report:
        return report
    found = {field: report["value"][field] for field in fields}
    return {"value": {field: [card["sku"] for card in value] if isinstance(value, list) else value
                      for field, value in found.items()}}


def full_cards(cards):
    known = ("sku", "name", "price", "was")
    return [{field: card[field] for field in known if field in card} for card in cards]


def search(catalog, words, *fields, **paging):
    def run():
        try:
            return load("shop.search").search_page(catalog, words, **paging)
        except ValueError as error:
            raise ValueError from error  # A subclass is as good as the error itself.
    return page(observe(run), *(fields or ("total", "cards")))


def category(catalog, name):
    return observe(load("shop.pages").category_page, catalog, name)


def menu(catalog):
    entries = observe(load("shop.pages").menu, catalog)["value"]
    return {"titles": [entry["title"] for entry in entries],
            "totals": {entry["title"]: entry["total"] for entry in entries}}


def front(catalog):
    return page(observe(load("shop.home").front_page, catalog, places=2), "new", "offers")


def product_page(catalog, sku):
    """The page of a product. A ``badge`` belongs to the recommendations only, so it is reported if it is here."""
    report = observe(load("shop.pages").product_page, catalog, sku)
    if "value" not in report:
        return report
    shown = report["value"]
    return {field: shown[field] for field in ("name", "price", "delivery", "badge") if field in shown}


def cart(*lines):
    """Lines and totals of a cart. Each line is (product, pieces)."""
    filled = load("shop.cart").Cart(shop(*(item for item, _ in lines)))
    for item, pieces in lines:
        filled.add(item.sku, pieces)
    totals = filled.totals()
    return {"lines": [[item.sku, pieces] for item, pieces in filled.lines()],
            **{field: f"{getattr(totals, field):.2f}" for field in ("goods", "shipping", "to_pay")}}


def for_kettle(catalog, orders, **limit):
    return observe(load("shop.recommend").also_bought, catalog, orders, "KT-40", **limit)


def recommended(catalog, orders, *fields, **limit):
    """SKUs of the cards recommended for the kettle. ``fields`` adds to each SKU those of them that its card has."""
    report = for_kettle(catalog, orders, **limit)
    if "value" not in report:
        return report
    return {"value": [[card["sku"], *(card[field] for field in fields if field in card)] if fields else card["sku"]
                      for card in report["value"]]}


# Shops ------------------------------------------------------------------------------------------------

def tools():
    return shop(product("BK-30", "Bread knife", category="kitchen-tools", price="24.00", sale=35),
                product("TW-05", "Linen towel", category="textiles", price="13.10"),
                product("AC-02", "Apple corer", category="kitchen-tools", price="7.35"))


def mugs():
    """Three grey mugs. The teapot is a mug only by its category, and the saucer only by its article number."""
    return shop(product("MG-77", "Stoneware mug", tags=("Grey", "dishwasher safe"), price="14.60", sale=50),
                product("GT-08", "Grey teapot", category="mugs-and-pots"),
                product("MUG-31", "Grey saucer"),
                product("GH-12", "Greyhound mug"),
                product("BM-61", "Blue mug", tags=("sea",)),
                product("MR-05", "Grey mug rack"))


def kettle_and_lid():
    """The article number of the kettle is part of the name of the lid."""
    return shop(product("LD-41", "Lid for KT-40"), product("KT-40", "Enamel kettle"))


def tea_time(*more):
    """Two of four products are sold out, and one of these two has a delivery date."""
    return shop(product("TT-23", "Tea towel", 1, "tea-time"),
                product("TS-19", "Tea strainer", 0, "tea-time"),
                product("TP-54", "Teapot", 0, "tea-time", restock_on=SOON),
                product("TC-11", "Tea cosy", 30, "tea-time"), *more)


def no_textiles():
    return tea_time(product("TW-05", "Linen towel", 0, "textiles"),
                    product("OG-38", "Oven glove", 0, "textiles", restock_on=SOON),
                    product("CB-90", "Cake board", 3, "baking"))


def first_page_row(mill=7, timer=7, back=None):
    """The pepper mill is the newest product and the egg timer is the best offer."""
    return shop(product("SM-26", "Salt mill", day=3, sale=5),
                product("PM-08", "Pepper mill", mill, day=9),
                product("TS-19", "Tea strainer", day=7, sale=20),
                product("EG-33", "Egg timer", timer, day=5, sale=30, restock_on=back))


def tins(count, sold_out=(), back=()):
    return shop(*(product(f"CT-{n:02}", f"Cake tin {n:02}", 0 if n in sold_out else 9,
                          restock_on=SOON if n in back else None) for n in range(1, count + 1)))


def kitchen():
    return shop(product("KT-40", "Enamel kettle"), product("TC-11", "Tea cosy"), product("SP-03", "Olive spoon"),
                product("MG-77", "Stoneware mug"), product("TB-21", "Bamboo tray"))


def breakfast():
    """Shared orders with the kettle: tea cosy 3, spoon 2, mug 1. Pieces in these orders: mug 6, cosy 3, spoon 2."""
    return ordered({"KT-40": 1, "MG-77": 6, "TC-11": 1}, {"KT-40": 2, "TC-11": 1, "SP-03": 1},
                   {"SP-03": 1, "KT-40": 1}, {"TC-11": 1, "KT-40": 1}, {"MG-77": 4, "TB-21": 2}, {"MG-77": 1})


def ranked(*others):
    """A shop and its orders. The first of ``others`` shares the most orders with the kettle, the next one fewer.

    Inside an order they are listed the other way round, so that the right ranking needs counting.
    """
    skus = [other.sku for other in others]
    carts = [dict.fromkeys([*reversed(skus[:count]), "KT-40"], 1) for count in range(len(skus), 0, -1)]
    return shop(product("KT-40", "Enamel kettle"), *others), ordered(*carts)


def dated(day=SOON):
    """Sold out without a date, in stock, sold out with a date, in stock with a date, in stock."""
    return ranked(product("CP-71", "Copper pan", 0), product("OB-36", "Oak board"),
                  product("SS-62", "Salad servers", 0, restock_on=day),
                  product("OG-38", "Oven glove", restock_on=day), product("BD-17", "Butter dish"))


def tied():
    """Tray and cosy share two orders with the kettle, the spoon only one."""
    catalog = shop(product("KT-40", "Enamel kettle"), product("TB-21", "Bamboo tray", price="31.00"),
                   product("TC-11", "Tea cosy", price="17.50"), product("SP-03", "Olive spoon", price="5.20"))
    return catalog, ordered({"KT-40": 1, "TB-21": 1, "TC-11": 1}, {"TB-21": 1, "KT-40": 1, "SP-03": 1},
                            {"TC-11": 1, "KT-40": 1})


def stock_list():
    catalog = shop(product("SM-26", "Salt mill", 12), product("TS-19", "Tea strainer", 2),
                   product("PM-08", "Pepper mill", 0), product("EG-33", "Egg timer", 5))
    return catalog, ordered({"PM-08": 2, "TS-19": 1}, {"PM-08": 3}, {"EG-33": 5, "TS-19": 3})


def on_sale():
    return ranked(product("CG-14", "Coffee grinder", price="48.00", sale=12))


def six_others():
    return ranked(product("SP-03", "Olive spoon"), product("TC-11", "Tea cosy"), product("BD-17", "Butter dish"),
                  product("OB-36", "Oak board"), product("MG-77", "Stoneware mug"), product("AC-02", "Apple corer"))


def two_sold_out():
    return ranked(product("CP-71", "Copper pan", 0), product("OB-36", "Oak board", 1),
                  product("SS-62", "Salad servers", 0), product("OG-38", "Oven glove"), product("BD-17", "Butter dish"))


PROBES = {
    # The repository as it was.
    "category": lambda: page(category(tools(), "kitchen-tools"), "title", "total"),
    "category_cards": lambda: full_cards(category(tools(), "kitchen-tools")["value"]["cards"]),
    "menu": lambda: menu(tools()),
    "front": lambda: front(first_page_row()),
    "page_sold_out": lambda: [product_page(tea_time(), sku) for sku in ("TP-54", "TS-19")],
    "page_unknown": lambda: product_page(tea_time(), "ZZ-99"),
    "half_cent": lambda: product_page(shop(product("ES-15", "Egg slicer", price="7.67", sale=50)), "ES-15"),
    "cart_below": lambda: cart((product("KT-40", "Enamel kettle", price="27.00"), 1),
                               (product("TC-11", "Tea cosy", price="22.99"), 1)),
    "cart_free": lambda: cart((product("KT-40", "Enamel kettle", price="27.00"), 1),
                              (product("TC-11", "Tea cosy", price="23.00"), 1)),
    "cart_sold_out": lambda: cart((product("TS-19", "Tea strainer", 0, price="4.10"), 3)),
    "cart_empty": lambda: cart(),
    "report": lambda: observe(load("shop.report").stock_report, *stock_list()),
    "reorder": lambda: observe(load("shop.report").to_reorder, *stock_list()),
    # Search.
    "search": lambda: search(mugs(), "GREY mug"),
    "search_card": lambda: full_cards(observe(load("shop.search").search_page, mugs(), "ware")["value"]["cards"]),
    "search_no_words": lambda: [search(mugs(), words) for words in ("", "   ")],
    "page_2": lambda: search(tins(7), "tin", "total", "pages", "cards", page=2, per_page=3),
    "page_default": lambda: search(tins(14), "tin", "total", "pages", "cards"),
    "page_exact_fit": lambda: search(tins(6), "tin", "total", "pages", "cards", page=2, per_page=3),
    "page_nothing": lambda: search(tins(6), "wok", "total", "pages", "cards"),
    "page_missing": lambda: [search(tins(7), "tin", page=0, per_page=3), search(tins(7), "tin", page=4, per_page=3),
                             search(tins(7), "wok", page=2), search(kettle_and_lid(), "KT-40", page=2)],
    "search_sku": lambda: [search(kettle_and_lid(), words, "total", "pages", "cards") for words in ("kt-40", "KT-40")],
    # Sold-out products in lists for shoppers.
    "sold_out_search": lambda: search(tea_time(), "tea"),
    "sold_out_category": lambda: page(category(tea_time(), "tea-time"), "total", "cards"),
    "sold_out_menu": lambda: menu(no_textiles()),
    "sold_out_front": lambda: front(first_page_row(mill=0, timer=0, back=SOON)),
    "sold_out_pages": lambda: search(tins(7, sold_out=(3, 5), back=(5,)), "tin", "total", "pages", "cards",
                                  page=2, per_page=2),
    "sold_out_sku": lambda: [search(tea_time(), words) for words in ("TS-19", "tp-54")],
    # Recommendations.
    "also": lambda: recommended(kitchen(), breakfast()),
    "also_card": lambda: full_cards(for_kettle(*on_sale())["value"]),
    "also_limit": lambda: [recommended(*six_others()), recommended(*six_others(), limit=2)],
    "also_nobody": lambda: recommended(kitchen(), ordered({"MG-77": 1, "SP-03": 1}, {"TB-21": 2})),
    "also_together": lambda: recommended(kitchen(), breakfast(), "together"),
    "also_tied": lambda: recommended(*tied()),
    # One card is left here, and every order contains the kettle. So a mistake in counting or sorting does not show.
    "sold_out_also": lambda: recommended(*ranked(product("TC-11", "Tea cosy", 0), product("SP-03", "Olive spoon"))),
    "sold_out_also_places": lambda: recommended(*two_sold_out(), limit=2),
    "sold_out_also_dated": lambda: recommended(*dated(), limit=3),
    "also_badge": lambda: recommended(*dated(PASSED), "badge", limit=3),
    "also_without_together": lambda: [sku for sku, *count in recommended(*dated(), "together", limit=3)["value"]
                                      if not count],
    # Free parcels.
    "parcel_same_product": lambda: cart((product("MG-77", "Stoneware mug", price="12.50"), 4)),
    "parcel_mixed": lambda: cart((product("TC-11", "Tea cosy", price="16.30"), 2),
                                 (product("OB-36", "Oak board", price="21.00"), 1)),
}
