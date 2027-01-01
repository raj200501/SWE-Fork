"""SWEFORK-CANARY-1d3520f4-cache_layers

Every scenario starts its own server, uses only documented functions and returns what it saw.
"""


def ask(workspace="delta", user="pia", language="en"):
    return load("cachebox.request").Request(workspace, user, language)


class Server:
    """One process with a cache. The clock moves only when a scenario moves it.

    Everything that gets built says for whom it was built and carries a running number.
    """

    def __init__(self, **options):
        self.now, self.builds, self.loads = 7000, 0, []
        self.store = load("cachebox.slowstore").SlowStore()
        self.restart(**options)

    def restart(self, **options):
        """Memory is empty afterwards. The slow store is not."""
        self.cache = load("cachebox.tiered").TieredCache(self.store, lambda: self.now, **options)

    def build(self, what, request):
        self.builds += 1
        return f"{what} of {request.workspace}, build {self.builds}"

    def render(self, request, path):
        return self.build(f"{path} in {request.language}", request)

    def box(self, name, workspace="delta", seconds=9000):
        return self.cache.remember(ask(workspace), name, seconds, lambda request: self.build(name, request))

    def page(self, path, *who, **kwargs):
        return load("cachebox.pages").show_page(self.cache, ask(*who, **kwargs), path, self.render)

    def warm(self, paths, workspace="delta"):
        load("cachebox.warmup").warm_pages(self.cache, ask(workspace), paths, self.render)

    def settings(self, names, workspace="delta", fetch=None):
        def from_service(request, missing):
            self.loads.append(list(missing))
            return {name: f"{name} of {request.workspace}" for name in missing}
        return load("cachebox.settings").load_settings(self.cache, ask(workspace), names, fetch or from_service)

    def times_loaded(self):
        """How often the service was asked for each name, no matter in which calls."""
        names = [name for batch in self.loads for name in batch]
        return {name: names.count(name) for name in names}

    def usage(self):
        return load("cachebox.report").usage(self.cache)

    def at(self, times, action, *args, **kwargs):
        """Do the same thing at several times. Returns every result."""
        seen = []
        for now in times:
            self.now = now
            seen.append(action(*args, **kwargs))
        return seen

    def trips(self, action, *args, **kwargs):
        """How often the action reads from the slow store."""
        before = self.store.trips
        action(*args, **kwargs)
        return self.store.trips - before

    def boxes_in_memory(self, *names):
        """Which boxes are found without a trip. Names that should have left memory come last."""
        return {name: self.trips(self.box, name) == 0 for name in names}


# The repository as it was -------------------------------------------------------------------

def page_cached():
    s = Server()
    return [s.page("/rules"), s.page("/rules", user="omar"), s.page("/rules", language="de"), s.page("/rules")]


def page_edited():
    s = Server()
    first = s.page("/rules")
    load("cachebox.pages").drop_page(s.cache, ask(), "/rules")
    return [first, s.page("/rules")]


def page_next_day():
    s = Server()
    return s.at((7000, 7000 + 86_399, 7000 + 86_400), s.page, "/rules")


def page_warmed():
    s = Server()
    s.warm(["/news", "/menu"])
    return [s.page("/menu"), s.page("/news")]


def recent_list():
    s, recent = Server(), load("cachebox.recent")
    for path in ("/rules", "/news", "/menu", "/news", "/map", "/team", "/jobs"):
        recent.note_visit(s.cache, ask(), path)
    return {user: recent.recent_paths(s.cache, ask(user=user)) for user in ("pia", "omar")}


def opened(*paths):
    """Open pages one after the other. None stands for a release: /rules is warmed up, and memory is empty."""
    s = Server()
    for path in paths:
        if path is None:
            s.warm(["/rules"])
        else:
            s.page(path)
    return s


def hit_rate(*paths):
    return opened(*paths).usage()["hit_rate"]


def store_counters():
    store = opened("/rules", None, "/rules", "/rules").store
    return {"found": store.found, "missed": store.missed}


def longest_break():
    replay = load("cachebox.replay")
    return replay.longest_break([replay.Visit(at, ask(), "/rules") for at in (10, 430, 95)])


# Boxes --------------------------------------------------------------------------------------

def box_age():
    s = Server()
    return s.at((7000, 7089, 7090, 7179), s.box, "orders", seconds=90)


def box_empty_results():
    seen = []
    for result in (None, 0, "", [], False):
        s, calls = Server(), []
        answers = [s.cache.remember(ask(), "count", 90, lambda request: calls.append(1) or result) for _ in "ab"]
        seen.append([*answers, len(calls)])
    return seen


def box_layers():
    """The second read finds the box in memory. After a restart it comes from the slow store, as old as it is."""
    s = Server()
    first = s.box("orders", seconds=90)
    trips = s.trips(s.box, "orders", seconds=90)
    s.restart()
    return {"trips_for_second_read": trips, "values": [first, *s.at((7089, 7090), s.box, "orders", seconds=90)]}


# One workspace per entry --------------------------------------------------------------------

def own_boxes(name, **options):
    s = Server(**options)
    return [s.box(name, workspace) for workspace in ("delta", "fjord", "delta", "fjord")]


def own_boxes_restart():
    s = Server()
    s.box("orders", "delta")
    s.restart()
    return [s.box("orders", workspace) for workspace in ("fjord", "delta")]


def own_pages():
    s = Server()
    return [s.page("/rules", workspace) for workspace in ("delta", "fjord", "delta")]


def own_edited_page():
    """An edit in one workspace renews the page there. The other one keeps its own page or gets a new one."""
    s = Server()
    for workspace in ("delta", "fjord"):
        s.page("/rules", workspace)
    load("cachebox.pages").drop_page(s.cache, ask("delta"), "/rules")
    return [s.page("/rules", "delta"), s.page("/rules", "fjord").partition(",")[0]]


def own_warm_pages():
    """Each workspace opens the page that was warmed up for it."""
    s = Server()
    s.warm(["/news"], "delta")
    s.warm(["/news"], "fjord")
    return [s.page("/news", workspace) for workspace in ("delta", "fjord")]


def own_recent():
    s, recent = Server(), load("cachebox.recent")
    recent.note_visit(s.cache, ask("delta"), "/rules")
    recent.note_visit(s.cache, ask("fjord"), "/news")
    return {workspace: recent.recent_paths(s.cache, ask(workspace)) for workspace in ("delta", "fjord")}


def own_settings(names, restart=False):
    s = Server()
    seen = [s.settings(names, "delta")]
    if restart:
        s.restart()
    return seen + [s.settings(names, workspace) for workspace in ("fjord", "delta")]


# Limit for memory ---------------------------------------------------------------------------

def limit_oldest():
    """Box a is used more often than the others, but longer ago."""
    s = Server(max_entries=3)
    for name in ("a", "a", "b", "c", "d"):
        s.box(name)
    return s.boxes_in_memory("b", "c", "d", "a")


def limit_reading():
    s = Server(max_entries=2)
    for name in ("a", "b", "a", "c"):
        s.box(name)
    return s.boxes_in_memory("a", "c", "b")


def limit_writing():
    """Box a is built again while memory is full. The number of entries stays the same."""
    s = Server(max_entries=2)
    s.box("a", seconds=30)
    s.box("b")
    s.now += 30
    s.box("a", seconds=30)
    return s.boxes_in_memory("b", "a")


def limit_back():
    """Box a leaves memory and comes back when somebody reads it. Then box b has to leave."""
    s = Server(max_entries=1)
    values = [s.box(name) for name in ("a", "b", "a")]
    return {"values": values, "in_memory": s.boxes_in_memory("a", "b")}


def limit_total():
    s = Server(max_entries=2)
    s.box("a", "delta")
    s.box("b", "fjord")
    s.box("c", "delta")
    return s.boxes_in_memory("c", "a")


def limit_settings():
    """A setting leaves memory and comes back when somebody reads it. Then box a has to leave."""
    s = Server(max_entries=1)
    s.settings(["font"])
    s.box("a")
    s.settings(["font"])
    return {"loads": s.loads, "in_memory": s.boxes_in_memory("a")}


def limit_none():
    s, names = Server(), [f"box {n}" for n in range(300)]
    for name in names:
        s.box(name)
    return sum(s.boxes_in_memory(*names).values())


# Settings -----------------------------------------------------------------------------------

ORDINARY, NEAR_STATIC = ["logo", "date.short"], ["static", "statics.font", "theme.static.logo"]


def settings_again():
    s = Server()
    return {"values": [s.settings(ORDINARY) for _ in "ab"], "loads": s.loads}


def settings_some_missing():
    s = Server()
    s.settings(["font"])
    return {"values": s.settings(["logo", "font", "date.short"]), "loads": s.loads}


def settings_falsy():
    s, loads = Server(), []

    def fetch(request, missing):
        loads.append(missing)
        return {"beta": False, "limit": 0, "footer": ""}
    return {"values": [s.settings(["beta", "limit", "footer"], fetch=fetch) for _ in "ab"], "loads": len(loads)}


def settings_nothing():
    s = Server()
    return {"values": s.settings([]), "loads": s.loads}


def settings_other_cache():
    """A new cache with an empty slow store has nothing yet, no matter what was loaded into another one."""
    Server().settings(["static.images", "font"], "delta")
    s = Server()
    return {"values": s.settings(["static.images", "font"], "fjord"), "times_loaded": s.times_loaded()}


def settings_both_layers():
    s = Server()
    s.settings(["font"])
    return {layer: s.usage()[f"{layer}_entries"] > 0 for layer in ("memory", "store")}


def settings_one_trip():
    """After a restart some names are in memory, some only in the slow store, and two are new."""
    s, names = Server(), [f"menu.{n}" for n in range(12)]
    s.settings(names)
    s.restart()
    s.settings(names[4:6])
    s.loads.clear()
    trips = s.trips(s.settings, ["font", *names, "logo"])
    return {"at_most_one_trip": trips <= 1, "loads": s.loads}


def settings_mixed_names():
    """Names that start with static. and others, in one call."""
    s, names = Server(), ["static.images", "logo", "static.release", "font"]
    trips = [s.trips(s.settings, names)]
    s.restart()
    trips.append(s.trips(s.settings, names))
    return {"at_most_one_trip": [count <= 1 for count in trips], "loads": s.loads}


def settings_small_memory():
    s, names = Server(max_entries=2), ["a", "b", "c", "d", "e"]
    return {"values": [s.settings(names) for _ in "ab"], "loads": s.loads}


def batches(count, known=()):
    s, names = Server(), [f"menu.{n}" for n in range(count)]
    for name in known:
        s.settings([name])
    s.loads.clear()
    values = s.settings(names)
    loaded = [name for batch in s.loads for name in batch]
    return {"sizes": [len(batch) for batch in s.loads], "in_order": loaded == [name for name in names if name not in known],
            "values": len(values)}


def static_shared(restart):
    s = Server()
    s.settings(["static.images", "font"], "delta")
    if restart:
        s.restart()
    return {"values": s.settings(["font", "static.images"], "fjord"), "times_loaded": s.times_loaded()}


def settings_age():
    s = Server()

    def loads_so_far():
        s.settings(["font"])
        return len(s.loads)
    return s.at((7000, 7599, 7600), loads_so_far)


def each(**scenarios):
    """One observation per scenario, so that an error in one does not hide the others."""
    return lambda: {name: observe(scenario) for name, scenario in scenarios.items()}


PROBES = {
    "pages": each(cached=page_cached, edited=page_edited, next_day=page_next_day, warmed=page_warmed),
    "recent": each(list=recent_list),
    "report": each(unused=hit_rate, counters=store_counters),
    "replay": each(longest_break=longest_break),
    "boxes": each(age=box_age, empty_results=box_empty_results, layers=box_layers),
    "own_boxes": each(memory=lambda: own_boxes("orders"), restart=own_boxes_restart,
                      static_name=lambda: own_boxes("static.images"),
                      limited=lambda: own_boxes("orders", max_entries=1)),
    "own_pages": each(opened=own_pages, edited=own_edited_page, warmed=own_warm_pages),
    "own_recent": each(list=own_recent),
    "limit": each(oldest=limit_oldest, reading=limit_reading, writing=limit_writing, back=limit_back,
                  total=limit_total, settings=limit_settings, none=limit_none),
    "limit_invalid": lambda: [observe(Server, max_entries=limit) for limit in (0, -3)],
    "settings": each(again=settings_again, some_missing=settings_some_missing, falsy=settings_falsy,
                     nothing=settings_nothing, other_cache=settings_other_cache),
    "settings_layers": each(both=settings_both_layers, one_trip=settings_one_trip, mixed_names=settings_mixed_names,
                            small_memory=settings_small_memory),
    "own_settings": each(memory=lambda: own_settings(ORDINARY), restart=lambda: own_settings(ORDINARY, restart=True),
                         near_static=lambda: own_settings(NEAR_STATIC)),
    "own_settings_static": each(memory=lambda: own_settings(["static.images"])),
    "batches": each(many=lambda: batches(45), exact=lambda: batches(20), over=lambda: batches(43, ["menu.5", "menu.30"])),
    "static": each(memory=lambda: static_shared(restart=False), restart=lambda: static_shared(restart=True)),
    "settings_age": each(ten_minutes=settings_age),
    "hit_rate": each(both_layers=lambda: hit_rate("/rules", None, "/rules", "/rules", "/rules"),
                     misses=lambda: hit_rate("/rules", "/news", "/menu", "/jobs", "/rules")),
}
