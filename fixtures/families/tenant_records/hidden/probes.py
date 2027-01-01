"""SWEFORK-CANARY-a3784f79-tenant_records

Each probe fills its own storage, calls the endpoints the way the web server does and returns what came back.
"""
from datetime import datetime

MAY, JUNE = datetime(2026, 5, 19, 14, 0), datetime(2026, 6, 2, 9, 15)


def record(number, title, body="", *, tenant="quarry", kind="memo", labels=(), related=(), owner="", gone=False):
    return load("records.models").Record(
        id=number, tenant=tenant, kind=kind, title=title, body=body, labels=tuple(labels), related=tuple(related),
        owner=owner, deleted_at=MAY if gone else None)


def fill(*records):
    storage = load("records.storage").Storage()
    for item in records:
        storage.write(item)
    return storage


def call(target, storage, *args, role="member", tenant="quarry", **kwargs):
    """Call module.function(storage, caller, ...). A module that is not there yet is an observation too."""
    def run():
        module, _, name = target.partition(".")
        caller = load("records.models").Caller(tenant, "Iris", role)
        return getattr(load("records." + module), name)(storage, caller, *args, **kwargs)
    return observe(run)


def pick(report, *names):
    """Only the named fields of a result."""
    result = report.get("value")
    return {"value": {n: result[n] for n in names if n in result}} if isinstance(result, dict) else report


def brief(report, *names):
    """The ids of the records in a result, and the named fields next to them."""
    result = report.get("value")
    if not isinstance(result, dict) or not isinstance(result.get("records"), list):
        return report
    return {"ids": [row["id"] for row in result["records"]], **{n: result[n] for n in names if n in result}}


def site():
    """Nothing is deleted. 308 belongs to another tenant, and 999 does not exist."""
    return fill(
        record(310, "Crane rope", "Replace it before winter.", kind="defect", labels=["crane", "worn"],
               related=[312, 999, 305], owner="Olaf"),
        record(305, "Blasting permit", "Valid for the north wall.", kind="permit", owner="Iris"),
        record(312, "Rope order", "Two coils for the big CRANE.", kind="order", labels=["crane"]),
        record(308, "Crane rope", "Hangs in the tower.", tenant="lighthouse", kind="defect", labels=["crane"]))


def yard():
    """402 and 411 are deleted, and 405 is related to one of them."""
    return fill(
        record(405, "Wheel loader", "Needs new tyres.", kind="machine", labels=["yard"], related=[402, 409]),
        record(402, "Old loader", "Sold to a farmer.", kind="machine", labels=["yard", "sold"], gone=True),
        record(411, "Fence", "Torn down.", kind="building", labels=["sold"], gone=True),
        record(409, "Fuel tank", "Holds 3000 litres.", kind="machine", labels=["yard"]),
        record(407, "Weighbridge", "Calibrated in May.", kind="building"))


def loaders():
    """801 and 804 are deleted. So is 806, but it belongs to another tenant."""
    return fill(
        record(801, "Old loader", "Sold.", owner="Olaf", gone=True),
        record(802, "Wheel loader", "Runs well."),
        record(803, "Tyres", "For the LOADER.", labels=["yard"]),
        record(804, "Loader manual", "Lost.", gone=True),
        record(805, "Loader keys", "In the office."),
        record(806, "Loader", "On the pier.", tenant="lighthouse", gone=True))


def holes(count, kinds=("memo",)):
    """Records 610, 620, 630 and so on, written in the opposite order."""
    return fill(*(record(600 + 10 * n, f"Drill hole {n}", kind=kinds[n % len(kinds)]) for n in range(count, 0, -1)))


def thinned_out(never_there=False):
    """1010, 1040, 1050 and 1060 are left. The others are deleted, or they were never there."""
    gone = (1020, 1030, 1070, 1080, 1090)
    return fill(*(record(n, f"Sample {n}", gone=n in gone) for n in range(1010, 1100, 10)
                  if not (never_there and n in gone)))


def listed(storage, **kwargs):
    return brief(call("listing.list_records", storage, **kwargs), "next_cursor")


def search(storage, text, **kwargs):
    return call("search.search_records", storage, text, **kwargs)


def reads():
    return {"get": call("reading.get_record", site(), 310),
            "other_tenant": call("reading.get_record", site(), 308),
            "count": [call("reading.count_records", site()), call("reading.count_records", site(), "defect")],
            "labels": call("labels.label_counts", site())}


def update():
    storage = site()
    changed = call("writing.update_record", storage, 310, {"title": "Crane rope B", "labels": ["replaced"]})
    return {"returned": changed, "stored": pick(call("reading.get_record", storage, 310), "record")}


def life():
    storage = site()
    steps = [call("writing.delete_record", storage, 312, JUNE), call("writing.restore_record", storage, 312),
             call("writing.restore_record", storage, 312, role="admin"),
             call("writing.restore_record", storage, 312, role="admin")]
    return {"steps": steps, "after": call("reading.get_record", storage, 312)}


def erase():
    storage = fill(
        record(521, "Visit of Tilda Berg", "TILDA BERG looked at the crane."),
        record(523, "Keys", "Returned by Tilda Berg.", gone=True),
        record(522, "Keys", "Still with Tilda Berg.", tenant="lighthouse"),
        record(524, "Berg and Sons", "Deliver gravel."))
    changed = observe(lambda: load("records.privacy").erase_name(storage, "quarry", "Tilda Berg"))
    return {"changed": changed, "live": pick(call("reading.get_record", storage, 521), "record"),
            "deleted": call("writing.restore_record", storage, 523, role="admin")}


def without_owner():
    storage = fill(record(531, "Loader", "Bought in 2021.", owner="Olaf"), record(531, "Wheel loader"))
    return pick(call("reading.get_record", storage, 531), "record")


def deleted_reads():
    counts = [pick(call("reading.count_records", yard(), *kind), "count") for kind in ((), ("machine",), ("building",))]
    return {"get": call("reading.get_record", yard(), 402),
            "related": pick(call("reading.get_record", yard(), 405), "related"),
            "count": counts, "labels": pick(call("labels.label_counts", yard()), "labels")}


def deleted_writes():
    """402 is deleted already. 409 gets deleted twice."""
    storage = yard()
    return {"update": call("writing.update_record", storage, 402, {"title": "Loader"}),
            "delete": [call("writing.delete_record", storage, number, JUNE) for number in (402, 409, 409)]}


def for_admins():
    return {"get": call("reading.get_record", yard(), 411, role="admin"),
            "count": pick(call("reading.count_records", yard(), role="admin"), "count"),
            "list": brief(call("listing.list_records", yard(), role="admin"))}


def cursor_gone():
    storage = holes(5)
    first = listed(storage, limit=2)
    call("writing.delete_record", storage, 620, JUNE)
    return [first, listed(storage, limit=2, cursor=620)]


def full_page():
    """All that is left fits on one page exactly, and only deleted records come after it."""
    page = listed(thinned_out(), limit=4)
    return {"ids": page["ids"], "as_if_never_there": page == listed(thinned_out(never_there=True), limit=4)}


def default_page():
    page = listed(holes(51))
    return [len(page["ids"]), page["next_cursor"]]


def two_of_three():
    """Members find three, so the limit leaves one out."""
    found = brief(search(loaders(), "loader", limit=2))["ids"]
    return {"number": len(found), "deleted": [n for n in found if n in (801, 804)]}


def four_of_five():
    """Admins find all five, so the limit leaves one out."""
    found = brief(search(loaders(), "loader", role="admin", limit=4), "total")
    return {**found, "number": len(found["ids"])}


def emptied(changes):
    storage = fill(record(951, "Gravel price", "42 euros per ton.", labels=["price", "draft"], owner="Olaf"))
    call("writing.update_record", storage, 951, changes)
    return pick(call("reading.get_record", storage, 951), "record")


PROBES = {
    # The repository as it was.
    "reads": reads,
    "update": update,
    "life": life,
    "erase": erase,
    "without_owner": without_owner,
    "split_labels": lambda: observe(lambda: load("records.importer").split_labels(" gravel;; north wall ;")),
    # The list and its pages.
    "list": lambda: {
        "all": pick(call("listing.list_records", site()), "status", "records"),
        "kind": brief(call("listing.list_records", site(), kind="order")),
        "nothing": pick(call("listing.list_records", site(), tenant="museum"), "status", "records")},
    "pages": lambda: [listed(holes(5), limit=2, cursor=cursor) for cursor in (None, 620, 640)],
    "page_exact_fit": lambda: [listed(holes(5), limit=5), listed(holes(5), limit=2, cursor=630),
                               listed(holes(6, ("memo", "order")), kind="order", limit=3)],
    "page_default": default_page,
    "page_kind": lambda: [listed(holes(6, ("memo", "order")), kind="order", limit=2, cursor=cursor)
                          for cursor in (None, 630)],
    "page_nothing": lambda: listed(holes(3), kind="order"),
    "page_limits": lambda: {"refused": [listed(holes(3), limit=limit) for limit in (0, 201)],
                            "accepted": [listed(holes(3), limit=limit) for limit in (1, 200)]},
    "page_cursor_gone": cursor_gone,
    # Deleted records.
    "deleted_reads": deleted_reads,
    "deleted_writes": deleted_writes,
    "deleted_list": lambda: [brief(call("listing.list_records", yard(), kind=kind))
                             for kind in (None, "machine", "building")],
    "deleted_admin": for_admins,
    "deleted_pages": lambda: [listed(thinned_out(), limit=3), listed(thinned_out(), limit=3, cursor=1050)],
    "deleted_full_page": full_page,
    # The search.
    "search": lambda: {
        "words": search(site(), "ROPE crane"),
        "part": brief(search(site(), "winter rep")),
        "nothing": pick(search(site(), "crane boat"), "status", "records"),
        "empty": [search(site(), text) for text in ("", " \n ")]},
    "search_limit": lambda: [len(brief(search(holes(23), "drill", **more))["ids"]) for more in ({"limit": 4}, {})],
    "search_total": lambda: [pick(search(holes(23), "drill", limit=4), "total"),
                             pick(search(holes(23), "drill tower"), "total")],
    "search_order": lambda: [brief(search(holes(4), "hole", **more)) for more in ({}, {"limit": 2})],
    "search_deleted": lambda: {
        "member": brief(search(loaders(), "loader"), "total"),
        "admin": brief(search(loaders(), "loader", role="admin"))},
    "search_deleted_limit": two_of_three,
    "search_admin": lambda: pick(search(loaders(), "loader", role="admin"), "records"),
    "search_admin_limit": four_of_five,
    # Updates with empty values.
    "empty_labels": lambda: emptied({"labels": []}),
    "empty_body": lambda: emptied({"body": "", "title": "Price of gravel"}),
}
