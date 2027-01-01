"""SWEFORK-CANARY-96464a8d-rate_limiter

Each probe sends its own requests through the documented classes and returns every answer.

Sequences about tenants or the health checker stay away from exact fits, full minutes and
requests that follow a refusal. Where they look at waiting times, the checks accept fixed periods
as well as a sliding window. So a slip in something else cannot look like a forgotten rule.
"""

START = 1_779_012_000  # 2026-05-17 10:00 UTC. A full hour, so shorter periods start here as well.
HEALTH = "health-checker"


def call(tenant, second, route="/reports", **more):
    return load("gatekeeper.request").Request(tenant, route, START + second, **more)


def hook(tenant, second, size, client="ledger-app", route="/incoming"):
    return call(tenant, second, route, client=client, size=size)


def limit(count, seconds):
    return load("gatekeeper.limits").Limit(count, seconds)


def overall(count, seconds):
    return load("gatekeeper.overall").OverallThrottle(limit(count, seconds))


def routes(**limits):
    """routes(reports=(2, 90)) allows 2 requests in 90 seconds on /reports."""
    return load("gatekeeper.routes").RouteThrottle({f"/{name}": limit(*pair) for name, pair in limits.items()})


def ask(throttle, calls, *fields):
    """The answers in order, each as a list of the named fields of the decision (default: all)."""
    fields = fields or ("allowed", "remaining", "retry_after")
    return observe(lambda: [[getattr(decision, name) for name in fields] for decision in map(throttle.check, calls)])


def hits(count, seconds, *times):
    """All fields of the answers of a sliding window on its own."""
    window = load("gatekeeper.window").SlidingWindow(limit(count, seconds))
    return observe(lambda: [[d.allowed, d.remaining, d.retry_after] for d in (window.hit(START + s) for s in times)])


def login(count, seconds, *steps):
    """Steps are (method, tenant, user, second). Returns what ``is_locked`` said each time."""
    guard = load("gatekeeper.login").LoginGuard(limit(count, seconds))
    seen = [getattr(guard, method)(call(tenant, second, "/login", user=user)) for method, tenant, user, second in steps]
    return {"value": [plain(answer) for answer, step in zip(seen, steps) if step[0] == "is_locked"]}


def slots(count, *steps):
    """Steps are (method, tenant, second of the request). Returns what ``start`` said each time."""
    places, sent, seen = load("gatekeeper.slots").Slots(count), {}, []
    for method, tenant, second in steps:
        request = sent.setdefault((tenant, second), call(tenant, second))
        answer = getattr(places, method)(request)
        if method == "start":
            seen.append(plain(answer))
    return {"value": seen}


def number(status):
    """HTTPStatus.ACCEPTED is as good as 202."""
    return int(status) if isinstance(status, int) and not isinstance(status, bool) else status


def webhooks(limits, *sent):
    gate = load("gatekeeper.webhooks").WebhookGate(*limits)
    return observe(lambda: [number(gate.receive(one)) for one in sent])


def usage(*calls):
    """For kiwi and for a tenant without requests: [seconds after the start, requests, bytes] per hour."""
    def rows(tenant):
        report = load("gatekeeper.usage").hourly_usage(list(calls), tenant)
        return [[hour.start - START, hour.requests, hour.received] for hour in report]
    return {"kiwi": observe(rows, "kiwi"), "nobody": observe(rows, "nobody")}


def header_samples():
    Decision, headers = load("gatekeeper.limits").Decision, load("gatekeeper.headers")
    return [headers.response_headers(one) for one in (Decision(False, 0, 17), Decision(True, 4), Decision(True))]


PROBES = {
    # The package as it was.
    "overall": lambda: ask(overall(3, 90), [call("kiwi", s) for s in (0, 5, 20, 30, 300)]),
    "overall_all_routes": lambda: ask(overall(2, 45), [
        call("kiwi", 0), call("kiwi", 1, "/search"), call("kiwi", 2, "/invoices")], "allowed"),
    "login": lambda: login(
        2, 100, ("failed", "kiwi", "rosa", 0), ("is_locked", "kiwi", "rosa", 5), ("failed", "kiwi", "rosa", 10),
        ("is_locked", "kiwi", "rosa", 20), ("is_locked", "kiwi", "tilo", 20), ("failed", "kiwi", "rosa", 50),
        ("is_locked", "kiwi", "rosa", 109), ("is_locked", "kiwi", "rosa", 110)),
    "login_success": lambda: login(
        2, 600, ("failed", "kiwi", "rosa", 0), ("succeeded", "kiwi", "rosa", 10), ("failed", "kiwi", "rosa", 20),
        ("is_locked", "kiwi", "rosa", 30), ("failed", "kiwi", "rosa", 40), ("is_locked", "kiwi", "rosa", 50)),
    "slots": lambda: slots(2, ("start", "kiwi", 0), ("start", "kiwi", 1), ("start", "kiwi", 2),
                           ("finish", "kiwi", 0), ("start", "kiwi", 3), ("start", "kiwi", 4)),
    "headers": lambda: observe(header_samples),
    "parse_limit": lambda: observe(load("gatekeeper.limits").parse_limit, "15/hour"),
    "policy_header": lambda: observe(load("gatekeeper.headers").policy_header, limit(7, 30)),
    # One limit per route.
    "route": lambda: ask(routes(reports=(2, 90)), [call("kiwi", s) for s in (0, 10, 20)]),
    "route_each": lambda: ask(routes(reports=(1, 90), search=(2, 90)), [
        call("kiwi", 0), call("kiwi", 1, "/search"), call("kiwi", 2), call("kiwi", 3, "/search"),
        call("kiwi", 4, "/search")], "allowed", "remaining"),
    "route_without_limit": lambda: ask(routes(reports=(1, 90)), [call("kiwi", s, "/invoices") for s in (0, 1)]),
    "route_later": lambda: ask(routes(reports=(1, 30)), [call("kiwi", s) for s in (0, 12, 200)]),
    # Every limit counts per tenant.
    "tenants_route": lambda: ask(routes(reports=(2, 90)), [
        call(tenant, s) for s, tenant in enumerate(("kiwi", "kiwi", "kiwi", "lumen", "lumen", "lumen"))], "allowed"),
    "tenants_overall": lambda: ask(overall(2, 45), [
        call(tenant, s) for s, tenant in enumerate(("kiwi", "lumen", "kiwi", "lumen", "kiwi", "mosaic"))], "allowed"),
    "tenants_login": lambda: login(
        2, 600, ("failed", "kiwi", "admin", 0), ("failed", "kiwi", "admin", 5), ("is_locked", "kiwi", "admin", 10),
        ("is_locked", "lumen", "admin", 10), ("failed", "lumen", "admin", 12), ("is_locked", "lumen", "admin", 13)),
    "tenants_login_success": lambda: login(
        2, 600, ("failed", "kiwi", "admin", 0), ("failed", "kiwi", "admin", 5), ("succeeded", "lumen", "admin", 6),
        ("is_locked", "kiwi", "admin", 10), ("succeeded", "kiwi", "admin", 20), ("is_locked", "kiwi", "admin", 21)),
    "tenants_slots": lambda: slots(
        2, ("start", "kiwi", 0), ("start", "kiwi", 1), ("start", "kiwi", 2), ("start", "lumen", 3),
        ("start", "lumen", 4), ("start", "lumen", 5), ("finish", "kiwi", 0), ("start", "lumen", 6),
        ("start", "kiwi", 7)),
    "tenants_route_wait": lambda: ask(routes(reports=(1, 60)), [
        call("kiwi", 5), call("lumen", 12), call("lumen", 20), call("kiwi", 30)], "allowed", "retry_after"),
    "tenants_overall_wait": lambda: ask(overall(1, 45), [
        call("kiwi", 3), call("lumen", 9), call("kiwi", 20), call("lumen", 24)], "allowed", "retry_after"),
    "health_route": lambda: ask(routes(reports=(1, 90)), [
        call(tenant, s, client=HEALTH) for s, tenant in enumerate(("kiwi", "kiwi", "lumen"))], "allowed"),
    "health_overall": lambda: ask(overall(1, 45), [
        call(tenant, s, "/search", client=HEALTH) for s, tenant in enumerate(("kiwi", "kiwi", "lumen"))], "allowed"),
    # Sliding window.
    "window": lambda: hits(3, 30, 0, 0, 25, 28, 31, 50, 54, 56),
    "window_edge": lambda: hits(1, 30, 0, 29, 30),
    "window_refused": lambda: hits(1, 50, 0, 20, 45, 51),
    "window_overall": lambda: ask(overall(2, 60), [
        call("kiwi", 50), call("kiwi", 55, "/search"), call("kiwi", 65), call("kiwi", 112, "/search")]),
    "window_route": lambda: ask(routes(search=(3, 20), reports=(1, 20)), [
        call("kiwi", 12, "/search"), call("kiwi", 15, "/search"), call("kiwi", 18), call("kiwi", 19, "/search"),
        call("kiwi", 21, "/search"), call("kiwi", 22), call("kiwi", 33, "/search")]),
    # Webhooks, one tenant.
    "webhooks": lambda: webhooks((1000, 60), hook("kiwi", 0, 400), hook("kiwi", 1, 500), hook("kiwi", 2, 200)),
    "webhooks_exact_fit": lambda: webhooks((1000, 60), hook("kiwi", 0, 640), hook("kiwi", 1, 360),
                                           hook("kiwi", 2, 1)),
    "webhooks_refused": lambda: webhooks((1000, 60), hook("kiwi", 0, 700), hook("kiwi", 1, 600),
                                         hook("kiwi", 2, 600), hook("kiwi", 3, 200)),
    "webhooks_window": lambda: webhooks((500, 30), hook("kiwi", 0, 300), hook("kiwi", 20, 150),
                                        hook("kiwi", 31, 300), hook("kiwi", 45, 100)),
    "webhooks_routes": lambda: webhooks(
        (100, 60), hook("kiwi", 0, 60, route="/incoming/payments"), hook("kiwi", 1, 30, route="/incoming/parcels"),
        hook("kiwi", 2, 20, route="/incoming/parcels")),
    "webhooks_senders": lambda: webhooks(
        (100, 60), hook("kiwi", 0, 60, "ledger-app"), hook("kiwi", 1, 30, "parcel-bot"),
        hook("kiwi", 2, 20, "parcel-bot")),
    "webhooks_too_large": lambda: webhooks((300, 60), hook("kiwi", 0, 1000), hook("kiwi", 1, 200),
                                           hook("kiwi", 2, 290)),
    "webhooks_too_large_edge": lambda: webhooks((300, 60), hook("kiwi", 0, 10), hook("kiwi", 1, 300),
                                                hook("kiwi", 2, 301)),
    "webhooks_defaults": lambda: webhooks((), hook("kiwi", 0, 999_999), hook("kiwi", 1, 2), hook("kiwi", 59, 2),
                                          hook("kiwi", 61, 2)),
    # Webhooks, several tenants.
    "webhooks_tenants": lambda: webhooks(
        (1000, 60), hook("kiwi", 0, 700), hook("lumen", 1, 700), hook("mosaic", 2, 900), hook("kiwi", 3, 400),
        hook("lumen", 4, 200)),
    "webhooks_tenants_later": lambda: webhooks(
        (1000, 60), hook("kiwi", 0, 800), hook("lumen", 50, 800), hook("kiwi", 130, 800), hook("lumen", 131, 800),
        hook("kiwi", 132, 800)),
    "webhooks_other_client": lambda: webhooks(
        (100, 60), hook("kiwi", 0, 80, "health-report"), hook("kiwi", 1, 30, "health-report"),
        hook("lumen", 2, 30, "health-report")),
    # Webhooks from the health checker.
    "health_webhooks": lambda: webhooks((100, 60), hook("kiwi", 0, 80, HEALTH), hook("kiwi", 1, 30, HEALTH),
                                        hook("lumen", 2, 30, HEALTH)),
    "health_when_full": lambda: webhooks((100, 60), hook("kiwi", 0, 90), hook("kiwi", 1, 20),
                                         hook("kiwi", 2, 50, HEALTH), hook("kiwi", 3, 60, HEALTH), hook("kiwi", 4, 20)),
    "health_not_counted": lambda: webhooks((100, 60), hook("kiwi", 0, 90, HEALTH), hook("kiwi", 1, 95),
                                           hook("kiwi", 2, 90, HEALTH), hook("kiwi", 3, 10)),
    "health_large": lambda: webhooks((100, 60), hook("kiwi", 0, 250, HEALTH), hook("kiwi", 1, 95)),
    # Usage report.
    "usage": lambda: usage(
        call("kiwi", 300, size=200), call("kiwi", 2400, size=50), call("lumen", 4200, size=999),
        call("kiwi", 8100, size=70), call("kiwi", 14340, size=5), call("lumen", 18100, size=40)),
    "usage_one_hour": lambda: usage(call("kiwi", 60, size=10), call("kiwi", 3599, size=3)),
    "usage_full_hour": lambda: usage(call("kiwi", 1800, size=20), call("kiwi", 7200, size=9)),
}
