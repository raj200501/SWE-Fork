"""What the user does to try the result out. Uses the sample data that is in the repository."""


def limit(count, seconds):
    return load("gatekeeper.limits").Limit(count, seconds)


def exports(first, last):
    """Requests to /export, chosen by their position in the file."""
    traffic = load("gatekeeper.traffic").read_traffic(WORKSPACE + "/data/traffic.csv")
    return [request for request in traffic if request.route == "/export"][first:last]


def replay(requests, count):
    throttle = load("gatekeeper.routes").RouteThrottle({"/export": limit(count, 60)})
    return observe(lambda: [[request.tenant, throttle.check(request).allowed] for request in requests])


def webhooks(max_bytes, *sent):
    """Each webhook is (size, client). They arrive one second apart."""
    gate, Request = load("gatekeeper.webhooks").WebhookGate(max_bytes, 60), load("gatekeeper.request").Request

    def status(second, size, client):
        answer = gate.receive(Request("lakeside", "/webhooks", 1_776_160_800 + second, client, size=size))
        return int(answer) if isinstance(answer, int) and not isinstance(answer, bool) else answer
    return observe(lambda: [status(second, *one) for second, one in enumerate(sent)])


def usage():
    traffic = load("gatekeeper.traffic").read_traffic(WORKSPACE + "/data/traffic.csv")
    return observe(lambda: [hour.requests for hour in load("gatekeeper.usage").hourly_usage(traffic, "lakeside")])


PROBES = {
    "exports_of_one": lambda: replay(exports(0, 4), 3),
    "exports_of_two": lambda: replay(exports(0, 5), 3),
    "exports_around_the_minute": lambda: replay(exports(5, 8), 2),
    "webhooks": lambda: webhooks(1000, (600, "web"), (300, "web"), (200, "web")),
    "webhook_from_health_checker": lambda: webhooks(500, (500, "web"), (100, "health-checker")),
    "usage": usage,
}
