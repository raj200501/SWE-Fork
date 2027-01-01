"""SWEFORK-CANARY-8411063a-audit_logger

Each probe makes its own events, uses only documented functions and returns what came out.
"""
import io
import json
from datetime import date, datetime, timedelta
from decimal import Decimal

MORNING = datetime(2026, 5, 18, 7, 5, 9)


class ScannerLost(Exception):
    """The error of the service that crashes here."""


def make(level, name, /, minute=0, **data):
    """An event, ``minute`` minutes after five past seven."""
    return load("auditlog.event").new_event(MORNING + timedelta(minutes=minute), level, name, **data)


def at(when, level="info"):
    return load("auditlog.event").new_event(datetime.fromisoformat(when), level, "car.counted")


def settings(debug=False):
    return load("auditlog.settings").Settings("kiosk", debug=debug)


def written(sink, stream, events):
    for event in events:
        sink.write(event)
    return stream.getvalue()


def console(*events, debug=False):
    stream = io.StringIO()
    return written(load("auditlog.console").ConsoleSink(stream, settings(debug)), stream, events)


def archive(*events):
    stream = io.StringIO()
    return written(load("auditlog.archive").ArchiveSink(stream, settings()), stream, events)


def alert(event, debug=False):
    return observe(load("auditlog.alerts").alert_for, settings(debug), event)


def rows(text):
    """The archive as lists of columns."""
    return [line.split("\t") for line in text.split("\n") if line]


def objects(text):
    return [json.loads(line) for line in text.split("\n") if line]


def values(data):
    """Every single value, no matter how deep it is and what its field is called, in a fixed order.

    The data of JSON lines is nested at first and flat later. Checks that are not about this use the values.
    """
    if isinstance(data, dict):
        data = list(data.values())
    if not isinstance(data, list):
        return [data]
    return sorted((value for item in data for value in values(item)), key=json.dumps)


def json_text(*events, **options):
    """Everything that has been written in the end. Only ``arrivals`` looks at when it was written."""
    stream = io.StringIO()
    sink = load("auditlog.jsonlines").JsonLinesSink(stream, **options)
    written(sink, stream, events)
    if hasattr(sink, "flush"):
        sink.flush()
    return stream.getvalue()


def json_data(event):
    """The data in the line of one event."""
    return objects(json_text(event))[0]["data"]


def arrivals(*steps, **options):
    """How many lines have arrived after each step, and which ones in the end.

    A step is an event, or None to call flush().
    """
    stream = io.StringIO()
    sink = load("auditlog.jsonlines").JsonLinesSink(stream, **options)
    counts = []
    for step in steps:
        sink.flush() if step is None else sink.write(step)
        counts.append(len(objects(stream.getvalue())))
    return {"lines": counts, "names": [line["name"] for line in objects(stream.getvalue())]}


def infos(*names):
    return [make("info", name) for name in names]


class Collector:
    """A sink that only remembers the names of the events."""

    def __init__(self):
        self.seen = []

    def write(self, event):
        self.seen.append(event["name"])


def filtered(minimum, *events):
    collector = Collector()
    sink = load("auditlog.levels").LevelFilter(collector, minimum)
    for event in events:
        sink.write(event)
    return collector.seen


def account_changed():
    """Secret fields whose values are not text, and other fields with similar names."""
    return make("info", "account.changed", password=719204, password_age="41 days", card_type="debit",
                card_number=["5100 2200", "3300 4400"], session_token={"visitor": 88, "parts": ["tm-4410", "aa"]})


def event_kept():
    """The values in the line, and the data of the event after it was written."""
    event = make("info", "locker.opened", locker=17, owner={"name": "Tilda Mork", "session_token": "tm-4410-aa"})
    return {"line": values(json_data(event)), "event": event["data"]}


def secret_batches():
    """Lines that are written because the batch is full, because of an error and by flush(): the values by event."""
    text = json_text(make("info", "pin.typed", terminal=4, password="kiwi-71-blue"),
                     make("info", "map.loaded", map={"zoom": 3, "api_key": "zone-b-991"}),
                     make("info", "gate.opened", gate="north"),
                     make("error", "scanner.lost", visits=[{"gate": "north", "session_token": "tm-4410-aa"}]),
                     make("info", "pass.bought", card={"kind": "debit", "card_number": "5100 2200 3300 4400"}), batch=2)
    return {line["name"]: values(line["data"]) for line in objects(text)}


def report(context, *events, debug=False):
    error = ScannerLost("scanner 4 does not answer")
    return observe(load("auditlog.crash").crash_report, settings(debug), error, context, list(events))


def parts(seen, *keys):
    """Only these keys of a report, because it may have more of them."""
    if not isinstance(seen.get("value"), dict):
        return seen
    return {"value": {key: seen["value"].get(key) for key in keys}}


def opened(seen):
    """The context of a report and the data of its events by name. Nothing else about it matters here."""
    if not isinstance(seen.get("value"), dict):
        return seen
    found = seen["value"]
    events = observe(lambda: {event["name"]: event["data"] for event in found["events"]})
    return {"value": {"context": found.get("context"), "events": events.get("value")}}


def names(seen):
    events = seen["value"]["events"] if isinstance(seen.get("value"), dict) else None
    return {"value": [event["name"] for event in events]} if isinstance(events, list) else seen


def few_events():
    """Two events in any order, and no events at all."""
    some, none = names(report({}, *infos("gate.opened", "gate.closed"))), names(report({}))
    return {"some": sorted(some.get("value", [])), "none": none}


def report_plain():
    """Seven events and no secret fields."""
    context = {"gate": "north", "car": {"plate": "KR-TM 88", "doors": [2, 4]}, "open": True}
    return report(context, *[make("info", f"step.{number}", number, number=number) for number in range(1, 8)])


def report_secrets():
    """All four secret fields, in the context and in the events."""
    context = {"session_token": "tm-4410-aa", "sign_up": {"visitor": "Tilda Mork", "password": "kiwi-71-blue"},
               "payments": [{"payer": "Anselm Roux", "card_number": "5100 2200 3300 4400"}],
               "map": {"zoom": 3, "api_key": "zone-b-991"}}
    return opened(report(context, make("info", "pin.typed", terminal=4, password="kiwi-71-blue"),
                         make("info", "visit.started", 1, visit={"gate": "north", "session_token": "tm-4410-aa"}),
                         make("warning", "card.refused", 2, tries=[{"card_number": "5100 2200 3300 4400", "code": 51}]),
                         make("info", "map.loaded", 3, api_key="zone-b-991", zoom=3)))


def report_event_kept():
    """An event in the report, and the data of the same event after that."""
    event = make("warning", "barrier.stuck", barrier={"lane": 6, "api_key": "zone-b-991"})
    return {"report": opened(report({"lane": 6}, event)), "event": event["data"]}


def report_debug_token():
    context = {"gate": "north", "session_token": "tm-4410-aa",
               "visit": {"devices": [{"kind": "watch", "session_token": "tm-4410-bb"}]}}
    return report(context, make("info", "gate.opened", gate="north"), debug=True)


def report_debug_mixed():
    """A session token right next to another secret field."""
    context = {"login": {"visitor": "Tilda Mork", "password": "kiwi-71-blue", "session_token": "tm-4410-aa"}}
    return report(context, debug=True)


def report_debug_rest():
    """The other secret fields in the context, and a session token in an event."""
    context = {"sign_up": {"visitor": "Tilda Mork", "password": "kiwi-71-blue"},
               "payments": [{"payer": "Anselm Roux", "card_number": "5100 2200 3300 4400"}], "api_key": "zone-b-991"}
    return opened(report(context, make("info", "visit.started", visit={"gate": "south", "session_token": "ar-7002-cc"}),
                         debug=True))


def summary(day, *events):
    return observe(load("auditlog.summary").daily_summary, list(events), date.fromisoformat(day))


PROBES = {
    # The repository as it was.
    "console": lambda: console(
        make("trace", "sensor.read", value=0.4), make("info", "gate.opened", gate="north", cars=3),
        make("warning", "lamps.broken", 1, deck="C", spots=["C1", "C2"])),
    "console_trace": lambda: console(make("trace", "sensor.read", value=0.4), debug=True),
    "archive": lambda: archive(
        make("warning", "lamps.broken", deck="C", spots=["C1", "C2"]), make("trace", "sensor.read", 1)),
    "archive_levels": lambda: [row[0] for row in rows(archive(*[
        make(level, "car.counted") for level in ("critical", "error", "warning", "info", "trace")]))],
    "alert": lambda: [alert(make(level, "gate.stuck", 41, gate="south", cars=12)) for level in ("error", "critical")],
    "level_filter": lambda: filtered("warning", *[make(level, f"{level}.came") for level in
                                                  ("error", "info", "warning", "trace", "critical")]),
    "unknown_level": lambda: observe(make, "fatal", "gate.stuck"),
    "summary": lambda: summary("2026-05-18", at("2026-05-17T23:59:59", "error"), at("2026-05-18T06:30:00"),
                               at("2026-05-18T23:59:59", "error"), at("2026-05-18T12:00:00"),
                               at("2026-05-19T00:00:01", "critical")),
    "pauses": lambda: observe(load("auditlog.replay").pauses,
                              [make("info", "car.counted", minute) for minute in (0, 2, 3)], 4),
    # JSON lines.
    "json_lines": lambda: objects(json_text(
        make("info", "gate.opened", gate="north", cars=3, wait=1.5),
        make("error", "note.left", 90, text="Schranke klemmt,\nbitte \"prüfen\"", read=False, by=None))),
    "json_other_types": lambda: values(json_data(make(
        "info", "pass.bought", valid_until=date(2026, 11, 30), paid={"price": Decimal("42.50"), "coins": [2, 5]}))),
    "batch_count": lambda: arrivals(*infos("a", "b", "c", "d", "e", "f", "g"), None, None, batch=3),
    "batch_default": lambda: arrivals(*infos("a", "b")),
    "batch_errors": lambda: arrivals(
        *infos("a", "b"), make("error", "c"), make("warning", "d"), make("critical", "e"), batch=10),
    "batch_starts_again": lambda: [arrivals(*infos("a"), make("error", "b"), *infos("c", "d", "e"), batch=3)["lines"],
                                   arrivals(*infos("a"), None, *infos("b", "c"), batch=2)["lines"]],
    "flat_names": lambda: json_data(make(
        "info", "lanes.checked", gate="north", car={"plate": "KR-TM 88", "doors": [2, 4]},
        lanes=[{"number": 3, "open": False}, {"number": 5, "open": True}])),
    "flat_deep": lambda: json_data(make(
        "info", "pass.seen", visit={"pass": {"kind": "year", "valid_until": date(2026, 11, 30)}},
        free_spots=[[6, 8], [9]])),
    # Secret fields.
    "secret_console": lambda: console(
        make("warning", "pin.refused", visitor="Tilda Mork", password="kiwi-71-blue", tries=3),
        make("info", "pass.bought", 1, payment={"payer": "Anselm Roux", "card_number": "5100 2200 3300 4400"},
             maps=[{"zone": "B", "api_key": "zone-b-991"}])),
    "secret_console_debug": lambda: console(
        make("trace", "visit.seen", gate="north", session_token="tm-4410-aa"), debug=True),
    "secret_archive": lambda: [json.loads(row[4]) for row in rows(archive(
        make("info", "visit.started", gate="north", session_token="tm-4410-aa"),
        make("error", "card.refused", tries=[{"code": 51, "card_number": "5100 2200 3300 4400"}, {"code": 14}]),
        make("info", "lockers.checked", 1, lockers=[[{"number": 6}, {"number": 8, "session_token": "tm-4410-aa"}],
                                                    [{"number": 9}]])))],
    "secret_archive_any_value": lambda: json.loads(rows(archive(account_changed()))[0][4]),
    "secret_alert": lambda: alert(make("critical", "map.lost", map={"zoom": 3, "api_key": "zone-b-991"},
                                       session_token="tm-4410-aa", visitors=12), debug=True),
    "secret_json": lambda: values(json_data(make(
        "info", "sign_up.sent", sign_up={"visitor": "Tilda Mork", "password": "kiwi-71-blue", "pages": [
            {"page": 1}, {"page": 2, "session_token": "tm-4410-aa"}]}))),
    "secret_json_any_value": lambda: json_text(account_changed()),
    "secret_event_kept": event_kept,
    "secret_batches": secret_batches,
    "report_secrets": report_secrets,
    "report_event_kept": report_event_kept,
    "report_debug_token": report_debug_token,
    "report_debug_mixed": report_debug_mixed,
    "report_debug_rest": report_debug_rest,
    # Crash report.
    "report_error": lambda: parts(report_plain(), "service", "error", "message"),
    "report_plain": report_plain,
    "report_few_events": few_events,
    "report_order": lambda: names(report({}, *[make("info", name, minute) for minute, name in
                                               enumerate(("gate.opened", "car.seen", "gate.closed"))])),
    # Summary of a day.
    "midnight": lambda: summary("2026-05-18", at("2026-05-18T00:00:00", "trace"), at("2026-05-18T09:00:00", "trace"),
                                at("2026-05-18T10:00:00")),
    "midnight_twice": lambda: summary("2026-05-18", at("2026-05-18T00:00:00", "warning"),
                                      at("2026-05-19T00:00:00", "error"), at("2026-05-17T23:00:00")),
}
