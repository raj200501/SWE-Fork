"""SWEFORK-CANARY-8a6b77cd-webhook_delivery

Each probe plays the servers of some customers, calls documented functions and returns what arrived.
"""
import dataclasses
import hashlib
import hmac
import json

TERN = "https://tern.example.org/crates"
KILN = "https://kiln.example.com/in?token=88"
DOCK = "https://dock.example.com/in"
ALWAYS = 99  # Times. Code that never gives up still comes to an end.


def endpoint(name="ferry", mode="live", **changes):
    values = {"url": f"https://{name}.example.org/crates", "secret": f"{name}-c41", "mode": mode}
    return load("hookline.endpoints").Endpoint(id=name, **(values | changes))


def registry(*endpoints):
    return load("hookline.endpoints").Registry(endpoints)


def event(number):
    return load("hookline.events").Event(f"c-{number}", "crate.loaded", {"port": "Tromsø", "crate": number})


def raw(body):
    return body if isinstance(body, bytes) else str(body).encode()


def rows(body):
    """The JSON objects in a body, one per line. If there is only one, it may have line breaks."""
    try:
        return [json.loads(raw(body))]
    except ValueError:
        return [json.loads(line) for line in raw(body).split(b"\n") if line.strip()]


class Wire:
    """A fake transport and the server at its other end, which keeps everything that arrives.

    The server gives the prepared answers first and `then` after that. `refuse` says how often it
    refuses a request that has a certain text in its address or its body.
    """

    def __init__(self, *answers, then=200, refuse=None):
        self.answers, self.then, self.refuse, self.got = list(answers), then, dict(refuse or {}), []
        self.transport = load("hookline.transport").FakeTransport(self.server)

    def server(self, url, headers, body):
        self.got.append((url, {name.lower(): value for name, value in headers.items()}, raw(body)))
        for text, left in self.refuse.items():
            if left > 0 and text in url + raw(body).decode():
                self.refuse[text] -= 1
                return 503
        return self.answers.pop(0) if self.answers else self.then

    def times(self):
        return [round(entry.at) for entry in self.transport.sent]

    def addresses(self):
        return [url for url, _, _ in self.got]

    def contents(self):
        return [{"to": url, "type": headers.get("content-type"), "rows": rows(body)}
                for url, headers, body in self.got]

    def groups(self):
        """First event, last event and number of events of each request."""
        ids = [[row["id"] for row in rows(body)] for _, _, body in self.got]
        return [[names[0], names[-1], len(names)] for names in ids]

    def signatures(self, *endpoints):
        """What a customer finds out about the signature of each request."""
        secrets, seen = {item.url: item.secret for item in endpoints}, []
        for url, headers, body in self.got:
            right = "sha256=" + hmac.new(secrets[url].encode(), body, hashlib.sha256).hexdigest()
            given = headers.get("x-hookline-signature")
            seen.append("missing" if given is None else "fits" if given == right else "wrong")
        return seen


def each(**parts):
    """Run every part on its own, so that an error in one of them does not hide the others."""
    return {name: observe(part) for name, part in parts.items()}


def signed(send, *modes):
    """Let `send` make a request to an endpoint in each mode, and check the signature."""
    seen = {}
    for mode in modes or ("live", "staging", "development"):
        wire, target = Wire(), endpoint("kiln", mode, secret=f"{mode} 5/x")
        send(wire, target)
        seen[mode] = wire.signatures(target)
    return seen


def repeated(send, *answers, then=200):
    """The result, when the requests came in, and how many different ones there were."""
    wire = Wire(*answers, then=then)
    result = send(wire, endpoint())
    different = {(url, body, tuple(sorted(headers.items()))) for url, headers, body in wire.got}
    return {"result": result, "times": wire.times(), "different": len(different)}


# What the repository had before. ---------------------------------------------------------------

def record():
    wire = Wire(202)
    status = wire.transport.post(KILN, {}, b"{}")
    return {"status": status, "arrived_at": wire.addresses(),
            "noted": [[entry.url, entry.status] for entry in wire.transport.sent]}


def ping():
    def send(wire, target):
        return load("hookline.ping").ping(wire.transport, target)

    def request():
        wire = Wire()
        send(wire, endpoint())
        return wire.contents()

    return each(request=request, answers=lambda: [send(Wire(then=status), endpoint()) for status in (204, 404, 0)],
                signed=lambda: signed(send), repeated=lambda: repeated(send, 500, 0))


def notices():
    names = ("tern", "kiln", "ferry")

    def send(wire, *endpoints):
        everybody = registry(*(endpoints or map(endpoint, names)))
        return load("hookline.notices").announce(wire.transport, everybody, "New prices in May.")

    def request():
        wire = Wire()
        send(wire)
        return {"times": wire.times(), "to": wire.addresses(), "rows": rows(wire.got[-1][2])}

    def signatures():
        wire, targets = Wire(), [endpoint(*pair) for pair in zip(names, ("staging", "development", "live"))]
        send(wire, *targets)
        return wire.signatures(*targets)

    def one_is_slow():
        """Seconds after the first request to the same address."""
        wire, times = Wire(refuse={"ferry.": 2}), {}
        missed = send(wire)
        for entry in wire.transport.sent:
            times.setdefault(entry.url, []).append(round(entry.at))
        return {"missed": missed, "times": {url: [at - seen[0] for at in seen] for url, seen in times.items()}}

    return each(request=request, missed=lambda: send(Wire(refuse={"tern.": ALWAYS, "ferry.": ALWAYS})),
                signed=signatures, repeated=one_is_slow)


def registration():
    def send(wire, target):
        known = registry(endpoint("tern"))
        outcome = observe(load("hookline.onboarding").register, wire.transport, known, target)
        return {"error": outcome.get("raised"), "known": [item.id for item in known]}

    return each(accepted=lambda: send(Wire(), endpoint()), refused=lambda: send(Wire(then=500), endpoint()),
                signed=lambda: signed(send), repeated=lambda: repeated(send, 500, 500, 500))


def archive():
    wire = Wire()
    for url in (KILN, TERN):
        wire.transport.post(url, {}, b"{}")
    result = load("hookline.archive").archive(wire.transport, list(wire.transport.sent))
    url, headers, body = wire.got[-1]
    return {"result": result, "to": url, "type": headers.get("content-type"),
            "rows": [[row["url"], row["status"]] for row in rows(body)]}


def rates(requests, *endpoints):
    """Success rates for a record with these addresses and answers."""
    wire = Wire()
    for url, _ in requests:
        wire.transport.post(url, {}, b"{}")
    sent = [dataclasses.replace(entry, status=status)
            for entry, (_, status) in zip(wire.transport.sent, requests, strict=True)]
    return {item.id: load("hookline.report").success_rate(sent, item) for item in endpoints}


def similar_addresses():
    day, night = endpoint("day", url=DOCK), endpoint("night", url=DOCK + "-night")
    first, second = endpoint("first", url=DOCK + "?key=a"), endpoint("second", url=DOCK + "/2?key=b")
    return each(both=lambda: rates([(DOCK, 200), (DOCK + "-night", 503), (DOCK, 201), (DOCK, 200)], day, night),
                query=lambda: rates([(DOCK + "?key=a", 500), (DOCK + "/2?key=b", 200), (DOCK + "?key=a", 0)],
                                    first, second),
                unused=lambda: rates([(DOCK, 200), (DOCK, 500)], day, night))


# Events and dead letters. ----------------------------------------------------------------------

def send_event(wire, target, number=7, **kwargs):
    return load("hookline.delivery").send_event(wire.transport, target, event(number), **kwargs)


def single_event():
    def request():
        wire = Wire()
        send_event(wire, endpoint("kiln", url=KILN))
        return wire.contents()

    statuses = (200, 204, 299, 300, 404, 0)
    return each(request=request, answers=lambda: [send_event(Wire(then=status), endpoint()) for status in statuses],
                signed=lambda: signed(send_event), repeated=lambda: repeated(send_event, 503, 0, 404),
                given_up=lambda: repeated(send_event, then=302))


def box_with(target, *numbers):
    """Dead letters in which these events are waiting for an endpoint."""
    box = load("hookline.deadletters").DeadLetters()
    for number in numbers:
        send_event(Wire(then=500), target, number, dead_letters=box)
    return box


def waiting(box, name="ferry"):
    return [letter.event.id for letter in box.waiting(name)]


def dead_letters():
    def send(wire, *numbers):
        box = box_with(endpoint())
        results = [send_event(wire, endpoint(), number, dead_letters=box) for number in numbers]
        return {"results": results,
                "waiting": [[letter.event.id, list(letter.answers)] for letter in box.waiting("ferry")]}

    return each(answers=lambda: send(Wire(503, 0, 429, 500, then=404), 12, 11),
                last_try=lambda: send(Wire(500, 500, 500, 200, then=500), 13, 14))


def redeliver(wire, box, *endpoints):
    """Send what is waiting for the first of these endpoints."""
    return load("hookline.deadletters").redeliver(wire.transport, registry(*endpoints), box, endpoints[0].id)


def three_waiting(**kwargs):
    wire, box = Wire(**kwargs), box_with(endpoint(), 23, 21, 22)
    result = redeliver(wire, box, endpoint())
    return {"result": result, "sent": list(dict.fromkeys(first for first, _, _ in wire.groups())),
            "waiting": waiting(box)}


def redelivery():
    def two_endpoints():
        box = box_with(endpoint(), 15, 16)
        send_event(Wire(then=500), endpoint("kiln"), 15, dead_letters=box)
        return {"result": redeliver(Wire(), box, endpoint(), endpoint("kiln")),
                "waiting": [waiting(box, name) for name in ("ferry", "kiln", "tern")]}

    def moved():
        wire = Wire()
        return {"result": redeliver(wire, box_with(endpoint(), 41), endpoint(url=KILN)), "to": wire.addresses()}

    def nothing():
        wire = Wire()
        return {"result": redeliver(wire, box_with(endpoint()), endpoint()), "requests": len(wire.got)}

    def send(wire, target):
        """The customer has got a new secret since the event was put there."""
        box = box_with(dataclasses.replace(target, secret="the old one"), 42)
        return [redeliver(wire, box, target), waiting(box, target.id)]

    return each(all=three_waiting, separate=two_endpoints, moved=moved, nothing=nothing,
                signed=lambda: signed(send), repeated=lambda: repeated(send, 500, 503))


# Batches. --------------------------------------------------------------------------------------

def send_batch(wire, target, numbers=(64, 63), **kwargs):
    return load("hookline.batch").send_batch(wire.transport, target, [event(n) for n in numbers], **kwargs)


def batch():
    def request():
        wire = Wire()
        send_batch(wire, endpoint("tern"), (52, 51, 53))
        return wire.contents()

    def empty():
        wire = Wire()
        return {"result": send_batch(wire, endpoint(), ()), "requests": len(wire.got)}

    return each(request=request, empty=empty,
                counts=lambda: [send_batch(Wire(then=status), endpoint()) for status in (202, 500, 300)],
                signed=lambda: signed(send_batch, "live", "staging"),
                repeated=lambda: repeated(send_batch, 503, 302, 0))


def groups():
    def send(count, **kwargs):
        wire = Wire(**kwargs)
        return {"result": send_batch(wire, endpoint(), range(1, count + 1)), "groups": wire.groups()}

    def one_refused():
        seen = send(130, refuse={'"c-70"': ALWAYS})
        return {"result": seen["result"], "first": list(dict.fromkeys(first for first, _, _ in seen["groups"]))}

    def signatures():
        """The request with the last event is refused once. What else is in it does not matter here."""
        wire = Wire(refuse={'"c-60"': 1})
        send_batch(wire, endpoint(), range(1, 61))
        tries = [at for at, (_, _, body) in zip(wire.times(), wire.got, strict=True) if b'"c-60"' in body]
        return {"signatures": sorted(set(wire.signatures(endpoint()))),
                "seconds_after_first_try": [at - tries[0] for at in tries]}

    return each(sizes=lambda: send(120), exact=lambda: [send(count)["groups"] for count in (50, 100)],
                one_refused=one_refused, signed=signatures)


def development():
    def send(wire, numbers):
        """The result, and what the signatures of the requests are like."""
        target = endpoint("kiln", "development")
        return send_batch(wire, target, numbers), wire.signatures(target)

    def request():
        wire = Wire()
        send(wire, (55, 54))
        return wire.contents()

    def busy():
        wire = Wire(500, 0)
        result, marks = send(wire, (57, 56))
        return {"result": result, "signatures": marks, "times": wire.times()}

    def many():
        """One event more than fits into a request."""
        wire = Wire()
        result, marks = send(wire, range(1, 52))
        return {"sizes": {"result": result, "groups": wire.groups()}, "signatures": sorted(set(marks))}

    return each(request=request, signed=lambda: signed(send_batch, "development"), repeated=busy, many=many)


def refused_batch():
    box = box_with(endpoint(), 71)
    return {"result": send_batch(Wire(then=500), endpoint(), (73, 72), dead_letters=box), "waiting": waiting(box)}


PROBES = {
    "unknown_endpoint": lambda: observe(registry(endpoint()).get, "nobody"),
    "uncommitted": lambda: [load("hookline.events").matches(*pair) for pair in (
        ("crate.*", "crate.lost"), ("crate.*", "crates.lost"), ("*", "ship.left"), ("crate.lost", "crate.lost"))],
    "record": record,
    "ping": ping,
    "notices": notices,
    "registration": registration,
    "archive": archive,
    "rate": lambda: rates([(TERN, 200), (KILN, 404), (TERN, 503), (TERN, 204), (KILN, 200), (TERN, 299)],
                          endpoint("tern", url=TERN), endpoint("kiln", url=KILN), endpoint("ferry")),
    "similar_addresses": similar_addresses,
    "single_event": single_event,
    "dead_letters": dead_letters,
    "redelivery": redelivery,
    "still_down": lambda: three_waiting(refuse={'"c-21"': ALWAYS}),
    "batch": batch,
    "groups": groups,
    "development": development,
    "refused_batch": refused_batch,
}
