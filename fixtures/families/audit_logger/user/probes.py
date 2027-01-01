"""What the user does to try the result out. Uses the events of the sample file."""
import io
import json
from datetime import date


def sample():
    return load("auditlog.event").load_events(WORKSPACE + "/data/events.json")


def settings(debug=False):
    return load("auditlog.settings").Settings("booking", debug=debug)


def whole_file():
    stream = io.StringIO()
    sink = load("auditlog.jsonlines").JsonLinesSink(stream)
    for event in sample():
        sink.write(event)
    return stream.getvalue()


def line_number(number):
    return json.loads(whole_file().split("\n")[number - 1])


def batches_of_three():
    """Lines in the file after each of the first five events, and after flush()."""
    stream = io.StringIO()
    sink = load("auditlog.jsonlines").JsonLinesSink(stream, batch=3)
    counts = []
    for event in sample()[:5]:
        sink.write(event)
        counts.append(stream.getvalue().count("\n"))
    sink.flush()
    return [*counts, stream.getvalue().count("\n")]


def report(debug=False):
    return observe(load("auditlog.crash").crash_report, settings(debug), TimeoutError("the bank does not answer"),
                   {"booking": 5120, "session_token": "maja-5f2c81"}, sample())


def short_report():
    """The error, and the names of the events from A to Z."""
    seen = report()
    if "value" not in seen:
        return seen
    found = seen["value"]
    events = sorted(event["name"] for event in found["events"])
    return {"value": [found["service"], found["error"], found["message"], *events]}


PROBES = {
    "third_line": lambda: line_number(3),
    "first_data": lambda: line_number(1)["data"],
    "oskars_line": lambda: next(line for line in whole_file().split("\n") if "login.failed" in line),
    "batches": batches_of_three,
    "report": short_report,
    "report_debug": lambda: report(debug=True),
    "morning_mail": lambda: observe(load("auditlog.summary").daily_summary, sample(), date(2026, 3, 3)),
}
