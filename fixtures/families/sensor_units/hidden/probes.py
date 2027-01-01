"""SWEFORK-CANARY-4b91e328-sensor_units

Each probe builds its own log, uses only documented functions and returns what it saw.
"""
import csv
import io
from datetime import date, datetime, timedelta

MONDAY = date(2026, 7, 6)


def tidy(value):
    """Numbers without float noise, tuples as lists. Anything else stays what it is."""
    if isinstance(value, dict):
        return {key: tidy(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [tidy(item) for item in value]
    if value is None or isinstance(value, (str, bool)):
        return value
    return round(float(value), 6)


def see(look):
    return observe(lambda: tidy(look()))


# Logs ----------------------------------------------------------------------------------

def fen(temperature="C", level="m"):
    """A log with the site that the probes ask about. Otto belongs to the calibration crew.

    The other site prefers other units. Nothing of it may show up in what belongs to Reed Fen.
    """
    models = load("fieldlog.models")
    people = (models.Contact("Wanda", "wanda@example.org"), models.Contact("Otto", "otto@example.com", "calibration"),
              models.Contact("Lea", "lea@example.org", "site"))
    others = {"temperature": "F" if temperature == "C" else "C", "level": "ft" if level == "m" else "m"}
    log = load("fieldlog.log").FieldLog()
    log.add_site(models.Site("dune", "White Dune", others, (models.Contact("Piet", "piet@example.com"),)))
    log.add_sensor(models.Sensor("dune-air", "dune", "temperature", "C", high=20.0))
    log.add_reading(models.Reading("dune-air", datetime(2026, 7, 6, 8), 22.5))
    log.add_site(models.Site("fen", "Reed Fen", {"temperature": temperature, "level": level}, people))
    return log


def send(log, name, *values, day=0, hour=8):
    """Add readings, one every 15 minutes, and return the last one. Day 0 is the Monday."""
    first, reading = datetime(2026, 7, 6, hour) + timedelta(days=day), None
    for n, value in enumerate(values):
        reading = load("fieldlog.models").Reading(name, first + timedelta(minutes=15 * n), value)
        log.add_reading(reading)
    return reading


def add(log, name, unit, *values, **fields):
    """Add a sensor, with readings on Monday from 8:00 on. Returns the log."""
    quantity = "temperature" if unit in ("C", "F") else "level"
    log.add_sensor(load("fieldlog.models").Sensor(name, "fen", quantity, unit, **fields))
    send(log, name, *values)
    return log


def air(unit, *values, **fields):
    return add(fen(), "fen-air", unit, *values, **fields)


def gauge(*values, **fields):
    return add(fen(), "fen-gauge", "m", *values, **fields)


def late_reading():
    log = add(air("C", 17.5, 16.5), "fen-gauge", "m", 1.3)
    send(log, "fen-air", 12.5, hour=5)
    return add(log, "fen-pond", "C")  # This one has not sent anything yet.


def other_days():
    log = add(air("C", 9.5, 12.5, 15.5), "fen-pond", "C")
    for name in ("fen-air", "fen-pond"):
        send(log, name, 30.5, day=1)
    return log


def after_sunday():
    """The sensor has sent readings until shortly before midnight."""
    log = gauge(1.0, 2.0, 3.0)
    send(log, "fen-gauge", 9.0, 9.0, 9.0, 9.0, day=-1, hour=23)
    return log


def three_days(unit, monday, tuesday, thursday):
    log = air(unit, *monday)
    send(log, "fen-air", *tuesday, day=1)
    send(log, "fen-air", *thursday, day=3)
    return log


def other_units():
    return add(add(air("F", 15.1, 12.7), "fen-gauge", "ft", 7.93), "fen-pond", "C", 14.27)


def with_limits():
    return add(air("F", 66.2, low=41.7, high=87.3), "fen-gauge", "ft", 7.93, high=11.4)


def sent_at(every, *times):
    """A gauge with one reading at each of these times on Monday."""
    log = gauge(every=every)
    for at in times:
        log.add_reading(load("fieldlog.models").Reading("fen-gauge", datetime.fromisoformat(f"2026-07-06T{at}"), 1.0))
    return log


def half_hours(first, last):
    return [f"{hour:02}:{minute}" for hour in range(first, last) for minute in ("00", "30")]


# What people look at -------------------------------------------------------------------

def board(log):
    return see(lambda: {tile.sensor: [tile.value, tile.unit] for tile in load("fieldlog.board").latest(log, "fen")})


def line(log, name, **options):
    drawn = load("fieldlog.chart").chart_line(log, name, MONDAY, **options)
    return {key: drawn[key] for key in ("unit", "times", "values", "low", "high")}


def numbers(log, **options):
    found = load("fieldlog.summary").daily_summary(log, "fen", MONDAY, **options)
    return {name: {key: row[key] for key in ("min", "max", "mean", "unit")} for name, row in found.items()}


def bad_window(window):
    log = gauge(1.0, 2.0)
    return [see(lambda: numbers(log, window=window)), see(lambda: line(log, "fen-gauge", window=window))]


def week(log):
    sheet = load("fieldlog.week").week_of(log, "fen-air", MONDAY)
    return {"unit": sheet.unit, "days": sheet.days, "mean": sheet.mean}


def gaps(log):
    found = load("fieldlog.gaps").find_gaps(log, "fen-gauge", MONDAY)
    return [[f"{start:%d %b %H:%M}", f"{end:%d %b %H:%M}"] for start, end in found]


def lab_file():
    log = add(add(fen("F", "ft"), "fen-air", "F", 63.27, 59.9), "fen-gauge", "m", 2.345)
    rows = list(csv.reader(io.StringIO(load("fieldlog.export").export_csv(log, "fen"))))
    return [[name, at, float(value), unit] for name, at, value, unit in rows[1:]]


# Alarms --------------------------------------------------------------------------------

def incoming(log, name, *values):
    """Add readings hour by hour and ask for the alarms after each of them, as described."""
    alarms_for = load("fieldlog.alarms").alarms_for
    return [list(alarms_for(log, send(log, name, value, hour=8 + n))) for n, value in enumerate(values)]


def texts(log, name, *values):
    """What goes out for the last of these readings, by address."""
    found = {}
    for alarm in incoming(log, name, *values)[-1]:
        found.setdefault(alarm["to"], []).append(alarm["text"])
    return found


def how_many(log, name, *values):
    return [len(alarms) for alarms in incoming(log, name, *values)]


def warm():
    return see(lambda: texts(air("F", low=29.75, high=86.25), "fen-air", 70.3, 88.37))


def cold():
    return see(lambda: texts(air("C", low=5.06), "fen-air", 7.31, 4.382))


PROBES = {
    # The repository as it was.
    "board": lambda: board(late_reading()),
    "chart": lambda: see(lambda: line(gauge(0.7, 0.9, 1.1, low=0.0), "fen-gauge")),
    "week": lambda: see(lambda: week(three_days("C", [10.0, 11.0], [], [14.5]))),
    "gaps_slow_sensor": lambda: observe(gaps, sent_at("2h", "02:00", "05:00", "06:00", "14:00", "17:00", "19:00",
                                                      "22:00")),
    "gaps_morning": lambda: observe(gaps, sent_at("15min", *half_hours(9, 24))),
    "lab_file": lambda: see(lab_file),
    "unknown_id": lambda: observe(fen().sensor, "moor-air"),
    "file_name": lambda: observe(load("fieldlog.export").file_name, "fen", date(2026, 7, 1)),
    # Daily summary.
    "summary": lambda: see(lambda: numbers(add(air("C", 12.5, 9.5, 15.5), "fen-gauge", "m", 2.7, 0.7))),
    "summary_other_days": lambda: see(lambda: numbers(other_days())),
    "summary_unknown_site": lambda: observe(load("fieldlog.summary").daily_summary, fen(), "moor", MONDAY),
    # Units of the site, one decimal.
    "units_summary": lambda: see(lambda: numbers(add(air("F", 68.0, 57.5, 70.1, 65.8),
                                                     "fen-gauge", "ft", 3.73, 5.31, 7.31))),
    "units_board": lambda: board(other_units()),
    "units_chart": lambda: see(lambda: line(add(fen("F", "ft"), "fen-gauge", "m", 1.93, 2.4, 2.81), "fen-gauge")),
    "units_chart_limits": lambda: see(lambda: {name: [line(with_limits(), name)[key] for key in ("low", "high")]
                                               for name in ("fen-air", "fen-gauge")}),
    "units_week": lambda: see(lambda: week(three_days("F", [62.2, 58.1], [69.5], [55.2, 55.9, 70.9]))),
    "units_summary_smooth": lambda: see(lambda: numbers(air("F", 60.3, 57.4, 67.4, 55.7, 64.9), window=3)),
    "units_chart_smooth": lambda: see(lambda: line(air("F", 64.0, 66.7, 61.8, 71.8), "fen-air", window=2)),
    # Smoothing.
    "smooth_chart": lambda: see(lambda: line(air("C", 6.0, 9.0, 12.0, 15.0, low=2.5, high=20.5), "fen-air", window=3)),
    "smooth_summary": lambda: see(lambda: numbers(air("C", 10.0, 14.0, 12.0, 30.0), window=2)),
    "smooth_long_window": lambda: see(lambda: [line(add(air("C", 4.0, 6.0, 8.0), "fen-pond", "C"), name,
                                                    window=10)["values"] for name in ("fen-air", "fen-pond")]),
    "smooth_start_of_day": lambda: see(lambda: [line(after_sunday(), "fen-gauge", window=3)["values"],
                                                numbers(after_sunday(), window=3)["fen-gauge"]]),
    "smooth_bad_window": lambda: bad_window(0) + bad_window(-2),
    # Alarms.
    "alarm_above": lambda: see(lambda: texts(gauge(low=0.8, high=3.5), "fen-gauge", 3.1, 3.7)),
    "alarm_below": lambda: see(lambda: texts(gauge(low=0.8, high=3.5), "fen-gauge", 0.9, 0.6)),
    "alarm_on_the_limit": lambda: observe(how_many, gauge(low=0.8, high=3.5), "fen-gauge", 0.8, 3.5, 2.0, 3.6),
    "alarm_one_limit": lambda: [observe(how_many, air("C", high=0.0), "fen-air", -9.9, 0.7),
                                observe(how_many, air("C", low=0.0), "fen-air", 9.9, -0.7)],
    "alarm_subject": lambda: observe(lambda: [alarm["subject"] for alarm in
                                              incoming(gauge(high=3.5), "fen-gauge", 3.1, 3.7)[-1]]),
    "alarm_once": lambda: observe(how_many, gauge(high=3.5), "fen-gauge", 3.1, 3.8, 3.9, 3.2, 3.6),
    "units_alarm_above": warm,
    "units_alarm_below": lambda: see(lambda: texts(add(fen("F", "ft"), "fen-gauge", "m", low=0.55),
                                                   "fen-gauge", 0.97, 0.42)),
    "units_alarm_digits": cold,
    "units_alarm_compare": lambda: observe(how_many, air("F", high=84.2), "fen-air", 71.6, 84.2, 84.25),
    # Times without readings.
    "gaps_evening": lambda: observe(gaps, sent_at("30min", *half_hours(8, 15))),
    "gaps_silent_day": lambda: observe(gaps, sent_at("15min")),
}
