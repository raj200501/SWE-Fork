"""What the user does to try the result out, with the stock file that is in the repository."""


def warehouse(name):
    return load("stockroom.loading").load_warehouses(WORKSPACE + "/data/stock.json")[name]


def pick(made, order):
    return observe(load("stockroom.picking").picking_list, made, order)


def second_shelf():
    north = warehouse("north")
    north.put_away("gloves-m", 15, "C-11")
    return north


def moves(*fields, emergency=False):
    """What the van should take from north to south, by SKU."""
    north, south = warehouse("north"), warehouse("south")
    south.emergency = emergency
    return observe(lambda: {move.sku: [getattr(move, field) for field in fields]
                            for move in load("stockroom.transfers").suggest_moves(north, south)})


PROBES = {
    "order": lambda: pick(warehouse("north"), {"gloves-m": 20, "thermo-dig": 4}),
    "saline_order": lambda: pick(warehouse("north"), {"saline-500": 20}),
    "two_shelves": lambda: observe(lambda: load("stockroom.picking").picking_list(second_shelf(), {"gloves-m": 20})),
    "van": lambda: moves("units"),
    "van_in_emergency": lambda: moves("units", "reserved", emergency=True),
    "reorder": lambda: observe(load("stockroom.reorder").reorder_list, warehouse("north")),
}
