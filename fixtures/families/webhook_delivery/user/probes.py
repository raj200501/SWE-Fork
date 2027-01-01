"""What the user does to try the result out. Uses the sample data the user can see."""
import hashlib
import hmac
import json


def sample():
    registry = load("hookline.endpoints").load_registry(WORKSPACE + "/data/endpoints.json")
    return registry, load("hookline.events").load_events(WORKSPACE + "/data/events.json")


def transport(*answers, then=200):
    """A fake transport that gets these answers, and then the same one every time."""
    left = list(answers)
    return load("hookline.transport").FakeTransport(lambda url, headers, body: left.pop(0) if left else then)


def given_signature(request):
    return {name.lower(): value for name, value in request.headers.items()}.get("x-hookline-signature")


def right_signature(request, endpoint):
    return "sha256=" + hmac.new(endpoint.secret.encode(), request.body, hashlib.sha256).hexdigest()


def send_event(line, number=0, **kwargs):
    registry, events = sample()
    return load("hookline.delivery").send_event(line, registry.get("lamps"), events[number], **kwargs)


def one_event():
    line = transport()
    result = send_event(line)
    return {"result": result, "requests": [[request.url, json.loads(request.body)] for request in line.sent]}


def signature():
    line = transport()
    send_event(line)
    request, lamps = line.sent[0], sample()[0].get("lamps")
    return {"event": json.loads(request.body)["id"],
            "signature_is_right": given_signature(request) == right_signature(request, lamps)}


def busy_server():
    line = transport(503)
    result = send_event(line)
    return {"result": result, "times": [round(request.at) for request in line.sent]}


def endpoint_down():
    module = load("hookline.deadletters")
    box = module.DeadLetters()
    for number in (0, 1):
        send_event(transport(then=0), number, dead_letters=box)
    waiting = [letter.event.id for letter in box.waiting("lamps")]
    return {"waiting": waiting, "redelivered": module.redeliver(transport(), sample()[0], box, "lamps")}


def batch(name):
    (registry, events), line = sample(), transport()
    result = load("hookline.batch").send_batch(line, registry.get(name), events)
    return {"result": result,
            "lines": [[json.loads(row)["id"] for row in request.body.splitlines()] for request in line.sent],
            "has_signature": [given_signature(request) is not None for request in line.sent]}


def staging_down():
    registry, _ = sample()
    line = load("hookline.transport").FakeTransport(lambda url, headers, body: 503 if "staging" in url else 200)
    for name in ("lamps", "lamps-staging"):
        load("hookline.ping").ping(line, registry.get(name))
    return load("hookline.report").success_rate(line.sent, registry.get("lamps-staging"))


PROBES = {
    "one_event": one_event,
    "signature": signature,
    "busy_server": busy_server,
    "endpoint_down": endpoint_down,
    "batch": lambda: batch("lamps"),
    "batch_development": lambda: batch("birch"),
    "staging_down": staging_down,
}
