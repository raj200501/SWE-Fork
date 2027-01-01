"""What the user does to try the result out. Uses the sample file that comes with the repository."""


def sample():
    storage = load("records.storage").Storage()
    load("records.importer").import_file(storage, WORKSPACE + "/data/sample.json")
    return storage


def ask(module, name, storage, tenant, *args, role="member", **kwargs):
    caller = load("records.models").Caller(tenant, "Mira", role)
    return observe(getattr(load("records." + module), name), storage, caller, *args, **kwargs)


def titles(report):
    """The titles on the screen, one per line."""
    return {"value": "\n".join(row["title"] for row in report["value"]["records"])} if "value" in report else report


def first_page():
    report = ask("listing", "list_records", sample(), "north-garage", limit=1)
    return [titles(report), report["value"].get("next_cursor", "missing")] if "value" in report else report


def no_labels():
    storage = sample()
    ask("writing", "update_record", storage, "harbor-cafe", 2, {"labels": []})
    return ask("reading", "get_record", storage, "harbor-cafe", 2)


def admin_marks():
    report = ask("search", "search_records", sample(), "harbor-cafe", "coffee", role="admin")
    return {"value": {row["title"]: row.get("deleted", "not marked") for row in report["value"]["records"]}} \
        if "value" in report else report


def erase_jon():
    return observe(load("records.privacy").erase_name, sample(), "harbor-cafe", "Jon")


PROBES = {
    "list": lambda: titles(ask("listing", "list_records", sample(), "north-garage")),
    "list_cafe": lambda: titles(ask("listing", "list_records", sample(), "harbor-cafe")),
    "erase_jon": erase_jon,
    "first_page": first_page,
    "search": lambda: titles(ask("search", "search_records", sample(), "harbor-cafe", "extinguisher june")),
    "search_as_admin": admin_marks,
    "no_labels": no_labels,
}
