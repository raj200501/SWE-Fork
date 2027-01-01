"""What the user does to try the result out. Uses the sample data the user can see."""
from datetime import date, datetime

MONDAY = date(2026, 3, 2)


def tidy(value):
    """What the user reads on the screen, without float noise in the last digits."""
    if isinstance(value, dict):
        return {key: tidy(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [tidy(item) for item in value]
    return value if value is None or isinstance(value, (str, bool)) else round(float(value), 6)


def sample():
    return load("fieldlog.log").FieldLog.from_file(WORKSPACE + "/data/sample.json")


def summary(name):
    found = load("fieldlog.summary").daily_summary(sample(), "mill", MONDAY)[name]
    return tidy({key: found[key] for key in ("min", "max", "mean", "unit")})


def smooth_chart():
    return tidy(load("fieldlog.chart").chart_line(sample(), "mill-gauge", MONDAY, window=2)["values"])


def alarms(name, value):
    """A new reading comes in on Tuesday afternoon. Who gets to read what?"""
    log, reading = sample(), load("fieldlog.models").Reading(name, datetime(2026, 3, 3, 15), value)
    log.add_reading(reading)
    return {alarm["to"]: alarm["text"] for alarm in load("fieldlog.alarms").alarms_for(log, reading)}


def gaps():
    found = load("fieldlog.gaps").find_gaps(sample(), "mill-gauge", MONDAY)
    return [f"{start:%d %b %H:%M} to {end:%d %b %H:%M}" for start, end in found]


PROBES = {
    "summary_gauge": lambda: observe(summary, "mill-gauge"),
    "summary_air": lambda: observe(summary, "mill-air"),
    "smooth_chart": lambda: observe(smooth_chart),
    "alarm_gauge": lambda: observe(alarms, "mill-gauge", 2.6),
    "alarm_air": lambda: observe(alarms, "mill-air", 87.44),
    "gaps": lambda: observe(gaps),
}
