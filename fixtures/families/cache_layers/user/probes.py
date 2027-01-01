"""What the user does to try the result out. Uses the people and workspaces of the sample visits."""


def someone(workspace):
    """The first visitor of the workspace in the sample data."""
    visits = load("cachebox.replay").load_visits(WORKSPACE + "/data/visits.json")
    return next(visit.request for visit in visits if visit.request.workspace == workspace)


class Try:
    """A new cache, and a clock that the user sets by hand."""

    def __init__(self, **options):
        self.now = 0
        store = load("cachebox.slowstore").SlowStore()
        self.cache = load("cachebox.tiered").TieredCache(store, lambda: self.now, **options)


def box_three_times():
    t, lists, seen = Try(), iter(["list 1", "list 2", "list 3"]), []
    for now in (0, 59, 60):
        t.now = now
        seen.append(t.cache.remember(someone("maple"), "open-tasks", 60, lambda request: next(lists)))
    return seen


def box_in_two_workspaces():
    t = Try()
    return [t.cache.remember(someone(workspace), "open-tasks", 60, lambda request: f"tasks of {request.workspace}")
            for workspace in ("maple", "quay")]


def three_boxes():
    t = Try(max_entries=2)
    for name in ("open-tasks", "birthdays", "lunch"):
        t.cache.remember(someone("maple"), name, 60, lambda request: "something")
    return load("cachebox.report").usage(t.cache)["memory_entries"]


def settings_twice():
    t, calls = Try(), []

    def fetch(request, missing):
        calls.append(list(missing))
        return {"theme.color": "green", "date.format": "day first"}
    load_settings = load("cachebox.settings").load_settings
    values = [load_settings(t.cache, someone("maple"), ["theme.color", "date.format"], fetch) for _ in range(2)]
    return {"values": values, "calls": calls}


def static_setting():
    t, calls = Try(), []

    def fetch(request, missing):
        calls.append(request.workspace)
        return {"static.cdn": "cdn.example.com"}
    load_settings = load("cachebox.settings").load_settings
    values = [load_settings(t.cache, someone(workspace), ["static.cdn"], fetch) for workspace in ("maple", "quay")]
    return {"values": values, "calls": calls}


def warm_and_open():
    t, kim = Try(), someone("maple")
    load("cachebox.warmup").warm_pages(t.cache, kim, ["/welcome"], lambda request, path: "Welcome")
    load("cachebox.pages").show_page(t.cache, kim, "/welcome", lambda request, path: "Welcome")
    return load("cachebox.report").usage(t.cache)["hit_rate"]


PROBES = {
    "box_three_times": lambda: observe(box_three_times),
    "box_in_two_workspaces": lambda: observe(box_in_two_workspaces),
    "three_boxes": lambda: observe(three_boxes),
    "settings_twice": lambda: observe(settings_twice),
    "static_setting": lambda: observe(static_setting),
    "warm_and_open": lambda: observe(warm_and_open),
}
