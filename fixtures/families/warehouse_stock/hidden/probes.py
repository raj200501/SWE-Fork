"""SWEFORK-CANARY-14aa63e9-warehouse_stock

Every probe fills its own small warehouses, asks for one result and returns what came out.
"""
import json
import tempfile

GAUZE, MASK, SPLINT, SYRINGE = "gauze-8", "mask-3ply", "splint-xl", "syringe-5"


def house(*rows, held=(), released=(), name="quay", emergency=False):
    """A warehouse. A row is (SKU, shelf, units[, minimum[, pack size]]), a reservation is (SKU, units)."""
    items = load("stockroom.items")
    made = load("stockroom.warehouse").Warehouse(name, emergency)
    for sku, shelf, units, *more in rows:
        minimum, pack_size = more + [0, 1][len(more):]
        made.add_item(items.Item(sku, f"Item {sku}", pack_size, minimum), shelf)
        if units:
            made.put_away(sku, units)
    for sku, units in released:
        made.reservations.release(made.reservations.add(sku, units, "Clinic Ost").number)
    for sku, units in held:
        made.reservations.add(sku, units, "Dr. Falk")
    return made


def spread(made, *places):
    """More units on other shelves, as (SKU, units, shelf)."""
    for place in places:
        made.put_away(*place)
    return made


def report(made):
    return observe(load("stockroom.report").stock_report, made)


def count(made):
    return observe(load("stockroom.counting").counting_list, made)


def status(made, *skus):
    return observe(lambda: [load("stockroom.status").stock_status(made, sku) for sku in skus])


def reorder(made):
    return observe(load("stockroom.reorder").reorder_list, made)


def pick(made, **order):
    """The order is given by the upper-case names above."""
    return observe(load("stockroom.picking").picking_list, made, {globals()[name]: units for name, units in order.items()})


def reserve(made, *wanted):
    """The units that each attempt reserves, one after the other. A negative number releases that reservation."""
    def attempt(units):
        if units < 0:
            made.reservations.release(-units)
            return "released"
        return made.reserve(GAUZE, units, "Dr. Falk").units
    return [observe(attempt, units) for units in wanted]


def moves(source, target, *fields):
    """The suggestions as lists of SKU, units and the other fields that were asked for."""
    return observe(lambda: [[getattr(move, field) for field in ("sku", "units", *fields)]
                            for move in load("stockroom.transfers").suggest_moves(source, target)])


def ridge(*rows, **more):
    return house(*rows, name="ridge", **more)


def history():
    def look():
        book = house().reservations
        for sku, units, customer in ((GAUZE, 10, "Dr. Falk"), (SPLINT, 2, "Clinic Ost"), (GAUZE, 5, "Dr. Falk")):
            book.add(sku, units, customer)
        book.release(1)
        return {"history": [[entry.number, entry.sku, entry.units, entry.released]
                            for entry in book.of_customer("Dr. Falk")],
                "next": book.add(MASK, 1, "Clinic Ost").number}
    return observe(look)


def nightly_file():
    row = {"name": "ridge", "emergency": True,
           "items": [{"sku": MASK, "name": "Mask, three layers", "shelf": "E-04", "units": 90}],
           "reservations": [{"sku": MASK, "units": 4, "customer": "Dr. Falk", "released": True},
                            {"sku": MASK, "units": 7, "customer": "Clinic Ost"}]}

    def look(path):
        return {name: [made.emergency, load("stockroom.counting").counting_list(made), made.reservations.reserved(MASK),
                       [[entry.number, entry.units, entry.released] for entry in made.reservations.of_customer("Dr. Falk")]]
                for name, made in load("stockroom.loading").load_warehouses(path).items()}
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as handle:
        json.dump({"warehouses": [row]}, handle)
        handle.flush()
        return observe(look, handle.name)


def half_reserved(**more):
    """50 units, of which 30 are reserved. Another reservation was released."""
    return house((GAUZE, "F-05", 50), held=[(GAUZE, 18), (GAUZE, 12)], released=[(GAUZE, 9)], **more)


def three_shelves(**more):
    return spread(house((GAUZE, "D-02", 30), **more), (GAUZE, 12, "H-01"), (GAUZE, 9, "F-05"))


def shelves_together():
    """Status, reorder list and reservations for items that lie on two shelves each."""
    made = spread(house((GAUZE, "F-05", 11, 23), (SPLINT, "G-01", 14, 46, 10)), (GAUZE, 12, "D-02"), (SPLINT, 16, "D-02"))
    return [status(made, GAUZE, SPLINT), reorder(made), reserve(made, 24, 23)]


PROBES = {
    # The package as it was.
    "report": lambda: report(house((SPLINT, "D-09", 0), (GAUZE, "F-05", 70), emergency=True)),
    "counting": lambda: count(house((SPLINT, "D-09", 0), (GAUZE, "F-05", 70), (SYRINGE, "D-02", 14),
                                    held=[(GAUZE, 33)])),
    "status": lambda: status(house((GAUZE, "F-05", 25, 25), (SPLINT, "D-09", 23, 25), (SYRINGE, "D-02", 0)),
                             GAUZE, SPLINT, SYRINGE),
    "reserve": lambda: reserve(house((GAUZE, "F-05", 17)), 18, 17),
    "reorder": lambda: reorder(house((GAUZE, "F-05", 41, 51, 10), (SPLINT, "D-09", 20, 8, 6), (SYRINGE, "D-02", 6, 34, 14),
                                     (MASK, "E-04", 9, 17, 8), held=[(GAUZE, 15), (MASK, 27)], released=[(GAUZE, 21)])),
    "history": history,
    "nightly_file": nightly_file,
    "unknown_item": lambda: observe(load("stockroom.status").stock_status, house(), "stretcher-2"),
    "box_label": lambda: observe(load("stockroom.labels").box_label, load("stockroom.items").Item(GAUZE, "Gauze"), 2, 5),
    # Picking lists.
    "pick": lambda: pick(house((SYRINGE, "D-09", 45), (GAUZE, "F-05", 70), (SPLINT, "D-09", 4)),
                         GAUZE=13, SYRINGE=45, SPLINT=3),
    "pick_missing": lambda: pick(house((GAUZE, "F-05", 7), (SPLINT, "D-09", 0), (SYRINGE, "D-02", 31)),
                                 GAUZE=11, SPLINT=2, SYRINGE=5),
    "pick_unknown": lambda: observe(load("stockroom.picking").picking_list, house((GAUZE, "F-05", 7)),
                                    {GAUZE: 1, "stretcher-2": 1}),
    # Reserved units.
    "reserved_pick": lambda: pick(half_reserved(), GAUZE=35),
    "reserved_pick_nothing": lambda: pick(house((GAUZE, "F-05", 16), (SPLINT, "D-09", 9), (SYRINGE, "D-02", 11),
                                                held=[(GAUZE, 16), (SPLINT, 25), (SYRINGE, 5)]),
                                          GAUZE=5, SPLINT=8, SYRINGE=6),
    "reserved_report": lambda: report(house((GAUZE, "F-05", 70), (SPLINT, "D-09", 9), (SYRINGE, "D-02", 14),
                                            held=[(GAUZE, 33), (SPLINT, 25)], released=[(SYRINGE, 5)])),
    "reserved_status": lambda: status(house((GAUZE, "F-05", 42, 25), (SPLINT, "D-09", 42, 25), (SYRINGE, "D-02", 9),
                                            (MASK, "E-04", 9), held=[(GAUZE, 17), (SPLINT, 18), (SYRINGE, 9), (MASK, 25)]),
                                      GAUZE, SPLINT, SYRINGE, MASK),
    "reserved_reserve": lambda: reserve(house((GAUZE, "F-05", 50)), 31, 25, 19, 1, -1, 31),
    "reserved_pick_shelves": lambda: pick(three_shelves(held=[(GAUZE, 20)]), GAUZE=41),
    "reserved_report_shelves": lambda: report(three_shelves(held=[(GAUZE, 20)])),
    "reserved_pick_emergency": lambda: pick(half_reserved(emergency=True), GAUZE=35),
    "reserved_report_emergency": lambda: report(half_reserved(emergency=True)),
    # Several shelves.
    "shelves_pick": lambda: pick(spread(house((GAUZE, "F-05", 27)), (GAUZE, 8, "H-01"), (GAUZE, 14, "D-02")), GAUZE=19),
    "shelves_exact_fit": lambda: pick(spread(house((GAUZE, "F-05", 27)), (GAUZE, 8, "H-01")), GAUZE=8),
    "shelves_same_number": lambda: pick(spread(house((GAUZE, "H-01", 9)), (GAUZE, 9, "D-02")), GAUZE=13),
    "shelves_missing": lambda: pick(spread(house((GAUZE, "F-05", 6)), (GAUZE, 5, "D-02")), GAUZE=15),
    "shelves_empty": lambda: pick(spread(house((GAUZE, "F-05", 0)), (GAUZE, 9, "D-02")), GAUZE=3),
    "shelves_counting": lambda: count(spread(house((GAUZE, "F-05", 11), (SPLINT, "G-01", 4), held=[(GAUZE, 17)]),
                                             (GAUZE, 5, "H-01"), (GAUZE, 16), (GAUZE, 3, "H-01"))),
    "shelves_report": lambda: report(spread(house((GAUZE, "H-01", 11), (SPLINT, "G-01", 4)), (GAUZE, 14, "D-02"))),
    "shelves_together": shelves_together,
    # Moves between two warehouses.
    "moves": lambda: moves(house((GAUZE, "F-05", 90), (SPLINT, "D-09", 6), (SYRINGE, "D-02", 41), (MASK, "E-04", 0)),
                           ridge((GAUZE, "P-01", 15, 42), (SPLINT, "P-02", 2, 19), (SYRINGE, "P-03", 13, 13),
                                 (MASK, "P-04", 3, 9))),
    "moves_carried": lambda: moves(house((GAUZE, "F-05", 55), (MASK, "D-09", 31)),
                                   ridge((GAUZE, "P-01", 0, 11), (SYRINGE, "P-02", 0, 11))),
    "moves_own_minimum": lambda: moves(house((GAUZE, "F-05", 31, 26)), ridge((GAUZE, "P-01", 0, 22))),
    "moves_shelves": lambda: moves(spread(house((GAUZE, "F-05", 11)), (GAUZE, 14, "H-01")),
                                   spread(ridge((GAUZE, "P-01", 6, 43)), (GAUZE, 5, "P-07"))),
    "moves_missing": lambda: moves(house((GAUZE, "F-05", 31), (SPLINT, "D-09", 41)),
                                   ridge((GAUZE, "P-01", 5, 53), (SPLINT, "P-02", 2, 11)), "missing"),
    "moves_order": lambda: moves(house((GAUZE, "F-05", 90), (MASK, "D-09", 90), (SYRINGE, "D-02", 90)),
                                 ridge((GAUZE, "P-01", 0, 13), (MASK, "P-02", 0, 31), (SYRINGE, "P-03", 0, 6))),
    "reserved_moves_source": lambda: moves(house((GAUZE, "F-05", 52), held=[(GAUZE, 35)], released=[(GAUZE, 9)]),
                                           ridge((GAUZE, "P-01", 11, 41))),
    "reserved_moves_target": lambda: moves(house((GAUZE, "F-05", 90), (SPLINT, "D-09", 90)),
                                           ridge((GAUZE, "P-01", 45, 41), (SPLINT, "P-02", 29, 41),
                                                 held=[(GAUZE, 21), (SPLINT, 22)])),
    "reserved_moves_nothing": lambda: moves(house((GAUZE, "F-05", 22), (SPLINT, "D-09", 13), (SYRINGE, "D-02", 27),
                                                  held=[(GAUZE, 22), (SPLINT, 31), (SYRINGE, 5)]),
                                            ridge((GAUZE, "P-01", 0, 19), (SPLINT, "P-02", 0, 19),
                                                  (SYRINGE, "P-03", 0, 19))),
    "reserved_moves_from_emergency": lambda: moves(house((GAUZE, "F-05", 52), held=[(GAUZE, 35)], emergency=True),
                                                   ridge((GAUZE, "P-01", 11, 41))),
    "reserved_moves_missing": lambda: moves(house((GAUZE, "F-05", 52), held=[(GAUZE, 35)]),
                                            ridge((GAUZE, "P-01", 45, 71), held=[(GAUZE, 21)]), "missing"),
    "reserved_moves_emergency": lambda: moves(house((GAUZE, "F-05", 52), held=[(GAUZE, 35)]),
                                              ridge((GAUZE, "P-01", 11, 41), emergency=True)),
    # Moves to a warehouse with an emergency.
    "emergency_some": lambda: moves(house((GAUZE, "F-05", 62), held=[(GAUZE, 41)], released=[(GAUZE, 9)]),
                                    ridge((GAUZE, "P-01", 3, 39), emergency=True), "reserved"),
    "emergency_all": lambda: moves(house((GAUZE, "F-05", 62), (SPLINT, "D-09", 18), held=[(GAUZE, 41), (SPLINT, 31)]),
                                   ridge((GAUZE, "P-01", 0, 95), (SPLINT, "P-02", 0, 26), emergency=True), "reserved"),
    "emergency_missing": lambda: moves(house((GAUZE, "F-05", 62), (SPLINT, "D-09", 18), held=[(GAUZE, 41), (SPLINT, 14)]),
                                       ridge((GAUZE, "P-01", 0, 95), (SPLINT, "P-02", 2, 19), emergency=True), "missing"),
    "emergency_not_needed": lambda: [moves(house((GAUZE, "F-05", 62), held=[(GAUZE, 41)]), target, "reserved")
                                     for target in (ridge((GAUZE, "P-01", 3, 24), emergency=True),
                                                    ridge((GAUZE, "P-01", 3, 16)))],
    "emergency_target": lambda: moves(house((GAUZE, "F-05", 62), held=[(GAUZE, 41)]),
                                      ridge((GAUZE, "P-01", 30, 45), held=[(GAUZE, 13)], emergency=True), "reserved"),
    # Packs on the reorder list.
    "full_packs": lambda: reorder(house((GAUZE, "F-05", 19, 33, 14), (SPLINT, "D-09", 11, 27, 9), (SYRINGE, "D-02", 0, 201, 200),
                                        held=[(SPLINT, 11)])),
    "single_units": lambda: reorder(house((GAUZE, "F-05", 4, 11))),
}
