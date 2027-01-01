"""SWEFORK-CANARY-e7dba3dd-slot_scheduler

Each probe fills its own schedule, uses only documented functions and returns what it saw.
A time has two sides that are looked at separately. ``moment`` says when something is, no matter
how it was written. ``offsets`` says how times were written, no matter when they are. So a feature
that finds the wrong day is not taken for one that forgot how we write times, and the other way round.
"""
from datetime import UTC, date, datetime, time, timedelta

TEACHERS = {  # id: name, place, and working hours
    "haruka": ("Haruka Mori", "Tokyo", 8, 16),
    "mateo": ("Mateo Rojas", "Bogota", 13, 21),
    "leilani": ("Leilani Akana", "Honolulu", 9, 17),
    "zeina": ("Zeina Haddad", "Dubai", 9, 17),
    "omar": ("Omar Nasser", "Dubai", 10, 18),
    "esi": ("Esi Boateng", "Accra", 9, 17),
    "pema": ("Pema Lama", "Kathmandu", 10, 18),
}
at = datetime.fromisoformat


def moment(value):
    return value.astimezone(UTC).strftime("%m-%d %H:%M")


def exact(value):
    return value.isoformat()


def offsets(values):
    """Every offset that occurs, each one once."""
    return sorted({value.strftime("%z") for value in values})


def school(*entries):
    """All teachers with these bookings. An entry that has only a date is a day off."""
    models = load("slots.models")
    schedule = load("slots.schedule").Schedule()
    for key, (name, place, opens, closes) in TEACHERS.items():
        schedule.add_teacher(models.Teacher(key, name, place, time(opens), time(closes)))
    for teacher, title, start, *end in entries:
        if end:
            schedule.add(teacher, title, at(start), at(end[0]))
        else:
            schedule.add_day_off(teacher, title, date.fromisoformat(start))
    return schedule


def spans(bookings, how):
    return [[how(booking.start), how(booking.end)] for booking in bookings]


def titles(bookings):
    return [booking.title for booking in bookings]


def free(schedule, teacher, day, minutes, **kwargs):
    return load("slots.free").free_slots(schedule, teacher, date.fromisoformat(day), minutes, **kwargs)


def gaps(*args, **kwargs):
    return observe(lambda: [[moment(start), moment(end)] for start, end in free(*args, **kwargs)])


def gap_offsets(*args, **kwargs):
    return observe(lambda: offsets(value for pair in free(*args, **kwargs) for value in pair))


def due(schedule, start, end, **kwargs):
    return list(load("slots.reminders").due_reminders(schedule, start, end, **kwargs))


def mailed(schedule, first, days, **kwargs):
    """What the mail program gets in these days. It asks for one hour after the other, as the user says.

    ``first`` is half past something in UTC. So no email is due exactly when an hour begins or ends, and a mistake
    there shows up only in the probe that is about it.
    """
    hours = [at(first) + timedelta(hours=number) for number in range(24 * days + 1)]
    return [pair for start, end in zip(hours, hours[1:]) for pair in due(schedule, start, end, **kwargs)]


# The repository as it was. -----------------------------------------------------------------------

LEA = ("omar", "Oud with Lea", "2026-06-09T09:00+02:00", "2026-06-09T10:30+02:00")     # 11:00 to 12:30 in Dubai
IVAN = ("omar", "Oud with Ivan", "2026-06-10T13:30+00:00", "2026-06-10T14:45+00:00")   # 17:30 to 18:45
NOA = ("omar", "Oud with Noa", "2026-06-11T20:00+03:00", "2026-06-11T21:30+03:00")     # 21:00 to 22:30
REX = ("omar", "Oud with Rex", "2026-06-12T05:00+02:00", "2026-06-12T05:45+02:00")     # 07:00 to 07:45
FAY = ("omar", "Oud with Fay", "2026-06-15T07:15+02:00", "2026-06-15T08:15+02:00")     # 09:15 to 10:15


def refused_overlap():
    schedule = school(("zeina", "Qanun with Rui", "2026-06-09T10:00+04:00", "2026-06-09T11:00+04:00"))
    end = at("2026-06-09T08:00+00:00")
    overlap = observe(schedule.add, "zeina", "Qanun with Tess", at("2026-06-09T06:59+00:00"), end)
    schedule.add("zeina", "Qanun with Bo", at("2026-06-09T07:00+00:00"), end)
    return [overlap, titles(schedule.bookings("zeina"))]


def moved(how, start):
    schedule = school(("esi", "Balafon with Kim", "2026-06-09T09:00+00:00", "2026-06-09T10:30+00:00"))
    lesson, = schedule.bookings("esi")
    return spans([schedule.move(lesson.id, at(start)), *schedule.bookings("esi")], how)


def payroll(*lessons):
    return observe(load("slots.payroll").month_hours, school(*lessons), lessons[0][0], 2026, 6)


def first_of_the_month():
    """June 1, 8:00 to 8:45, and July 1, 8:15 to 9:45 in Tokyo. In UTC, both are still in the month before."""
    return payroll(("haruka", "Koto with Eli", "2026-05-31T16:00-07:00", "2026-05-31T16:45-07:00"),
                   ("haruka", "Koto with Eli", "2026-06-30T16:15-07:00", "2026-06-30T17:45-07:00"))


# Times as they are kept. ---------------------------------------------------------------------------

def kept():
    schedule = school()
    made = schedule.add("omar", "Oud with Ada", at("2026-06-03T23:30-07:00"), at("2026-06-04T00:15-07:00"))
    return spans([made, *schedule.bookings("omar")], exact)


def kept_day_off():
    schedule = school()
    made = schedule.add_day_off("haruka", "Concert in Osaka", date(2026, 6, 12))
    return spans([made, *schedule.bookings("haruka")], exact)


# Free time. ----------------------------------------------------------------------------------------

def koto_day():
    """Haruka works from 8:00 to 16:00 and has lessons from 9:30 to 10:15 and from 11:00 to 12:30."""
    return school(("haruka", "Koto with Ben", "2026-06-09T02:00+00:00", "2026-06-09T03:30+00:00"),
                  ("haruka", "Koto with Ana", "2026-06-08T21:30-03:00", "2026-06-08T22:15-03:00"),
                  ("haruka", "Koto with Cem", "2026-06-10T10:00+09:00", "2026-06-10T11:00+09:00"),
                  ("esi", "Balafon with Kim", "2026-06-09T04:00+00:00", "2026-06-09T05:00+00:00"))


def over_the_edges():
    """Lessons from 7:30 to 8:30, from 15:30 to 17:00 and from 18:00 to 19:00."""
    return school(("haruka", "Koto with Ana", "2026-06-09T07:30+09:00", "2026-06-09T08:30+09:00"),
                  ("haruka", "Koto with Ben", "2026-06-09T15:30+09:00", "2026-06-09T17:00+09:00"),
                  ("haruka", "Koto with Cem", "2026-06-09T18:00+09:00", "2026-06-09T19:00+09:00"))


def tiple_tuesdays():
    """Mateo works from 13:00 to 21:00. Each Tuesday something else is booked, and Sol is at a time that Ida has too.

    The first three Tuesdays all have a gap of an hour or more around 20:00, but what they share is only half an hour.
    """
    return school(("mateo", "Tiple with Ida", "2026-06-09T15:00-05:00", "2026-06-09T16:30-05:00"),
                  ("mateo", "Tiple with Uma", "2026-06-09T20:30-05:00", "2026-06-09T21:15-05:00"),
                  ("mateo", "Tiple with Sol", "2026-06-16T15:30-05:00", "2026-06-16T16:00-05:00"),
                  ("mateo", "Tiple with Jan", "2026-06-16T17:30-05:00", "2026-06-16T18:00-05:00"),
                  ("mateo", "Tiple with Liv", "2026-06-23T19:00-05:00", "2026-06-23T20:00-05:00"),
                  ("mateo", "Tiple with Ray", "2026-06-30T13:00-05:00", "2026-06-30T14:00-05:00"))


# Weekly lessons. -----------------------------------------------------------------------------------

def four_mondays():
    """The bookings that came back, and the bookings that are in the schedule now."""
    schedule = school()
    made = schedule.add_weekly("omar", "Oud with Lea", at("2026-06-01T08:00+02:00"), at("2026-06-01T09:00+02:00"),
                               date(2026, 6, 22))
    return {"returned": made, "booked": schedule.bookings("omar")}


def last_day():
    """8:15 on Mondays in Tokyo and 20:00 on Tuesdays in Bogota. For the students it is Sunday and Wednesday."""
    schedule = school()
    haruka = schedule.add_weekly("haruka", "Koto with Dan", at("2026-06-07T19:15-04:00"), at("2026-06-07T20:00-04:00"),
                                 date(2026, 6, 21))
    mateo = schedule.add_weekly("mateo", "Tiple with Ida", at("2026-06-10T03:00+02:00"), at("2026-06-10T03:45+02:00"),
                                date(2026, 6, 23))
    return {"tokyo": [moment(lesson.start) for lesson in haruka], "bogota": [moment(lesson.start) for lesson in mateo]}


def all_or_nothing():
    schedule = school(("haruka", "Concert in Osaka", "2026-06-22"))
    report = observe(schedule.add_weekly, "haruka", "Koto with Dan", at("2026-06-08T08:15+09:00"),
                     at("2026-06-08T09:00+09:00"), date(2026, 6, 29))
    return [report, titles(schedule.bookings("haruka"))]


# Reminders. ----------------------------------------------------------------------------------------

def busy_week():
    return school(("haruka", "Koto with Ben", "2026-06-10T01:15+02:00", "2026-06-10T02:00+02:00"),   # 8:15 in Tokyo
                  ("haruka", "Koto with Cem", "2026-06-10T14:00+09:00", "2026-06-10T15:00+09:00"),   # On the same day.
                  ("mateo", "Tiple with Ida", "2026-06-11T02:30+02:00", "2026-06-11T03:15+02:00"),   # 19:30 on the 10th
                  ("pema", "Sarangi with Nils", "2026-06-10T07:15+02:00", "2026-06-10T08:00+02:00"),
                  ("omar", "Studio day", "2026-06-10T00:00+04:00", "2026-06-11T00:00+04:00"),        # Not a day off.
                  ("omar", "Graduation", "2026-06-11"),
                  ("leilani", "Moving house", "2026-06-10"),
                  ("esi", "Balafon with Kim", "2026-07-01T09:00+00:00", "2026-07-01T10:00+00:00"))


TWO_DAYS = ("2026-06-09T06:00+05:30", 2)
SIX_WEEKS = ("2026-06-01T06:00+05:30", 42)  # A reminder on a wrong day is in here as well.


def send_offsets():
    found = mailed(busy_week(), *SIX_WEEKS)
    return {"lessons": offsets(send_at for send_at, booking in found if " with " in booking.title),
            "24_hours": offsets(send_at for send_at, booking in found if booking.title == "Studio day"),
            "days_off": offsets(send_at for send_at, booking in found if booking.day_off)}


def day_off_clocks():
    found = mailed(busy_week(), *SIX_WEEKS)
    return {booking.title: f"{send_at:%H:%M %z}" for send_at, booking in found if booking.day_off}


def one_teacher(teacher):
    return sorted({booking.title for _, booking in mailed(busy_week(), *SIX_WEEKS, teacher_id=teacher)})


def before_and_after(border):
    """The hour that ends at this time, and the hour that begins then."""
    schedule, hour = busy_week(), timedelta(hours=1)
    return [sorted(titles(booking for _, booking in due(schedule, start, start + hour)))
            for start in (border - hour, border)]


def in_order():
    schedule = school(("mateo", "Tiple with Jan", "2026-06-16T14:00-05:00", "2026-06-16T15:00-05:00"),
                      ("zeina", "Qanun with Rui", "2026-06-16T10:00+04:00", "2026-06-16T11:00+04:00"),
                      ("omar", "Oud with Lea", "2026-06-16T12:00+04:00", "2026-06-16T13:00+04:00"),
                      ("haruka", "Koto with Cem", "2026-06-16T10:00+09:00", "2026-06-16T11:00+09:00"))
    return titles(booking for _, booking in mailed(schedule, "2026-06-15T06:00+05:30", 1))


PROBES = {
    # The repository as it was.
    "agenda_accra": lambda: observe(load("slots.agenda").agenda, school(
        ("esi", "Balafon with Uli", "2026-06-10T14:30+00:00", "2026-06-10T15:15+00:00"),
        ("esi", "Balafon with Kim", "2026-06-09T11:00+02:00", "2026-06-09T12:00+02:00"),
        ("esi", "Choir trip", "2026-06-11")), "esi"),
    "earliest_first": lambda: titles(school(
        ("omar", "Oud with Lea", "2026-06-09T12:00+09:00", "2026-06-09T12:30+09:00"),
        ("omar", "Oud with Max", "2026-06-09T01:00-05:00", "2026-06-09T01:30-05:00"),
        ("omar", "Oud with Pia", "2026-06-09T04:30+00:00", "2026-06-09T05:00+00:00")).bookings("omar")),
    "overlap": refused_overlap,
    "moved": lambda: moved(moment, "2026-06-10T15:15+02:00"),
    "unknown_teacher": lambda: observe(school().bookings, "nobody"),
    "hours": lambda: payroll(LEA, IVAN, FAY, ("omar", "Wedding", "2026-06-13")),
    "hours_first_of_the_month": first_of_the_month,
    "from_hours": lambda: observe(load("slots.durations").from_hours, "2:05"),
    # Free time.
    "free": lambda: gaps(koto_day(), "haruka", "2026-06-09", 60),
    "free_exact_length": lambda: gaps(koto_day(), "haruka", "2026-06-09", 45),
    "free_over_the_edges": lambda: gaps(over_the_edges(), "haruka", "2026-06-09", 30),
    "free_or_off": lambda: [gaps(school(("mateo", "Trip to Cali", "2026-06-10")), "mateo", day, 60)
                            for day in ("2026-06-09", "2026-06-10")],
    "free_offsets": lambda: gap_offsets(koto_day(), "haruka", "2026-06-09", 60),
    # Times as they are kept and printed.
    "kept": kept,
    "kept_day_off": kept_day_off,
    "moved_exact": lambda: moved(exact, "2026-06-10T22:15-07:00"),
    "agenda_tokyo": lambda: observe(load("slots.agenda").agenda, school(
        ("haruka", "Koto with Ben", "2026-06-09T02:00+00:00", "2026-06-09T03:30+00:00"),
        ("haruka", "Koto with Dan", "2026-06-09T08:15+09:00", "2026-06-09T09:00+09:00")), "haruka"),
    # Weekly lessons.
    "weekly": lambda: {name: spans(found, moment) for name, found in four_mondays().items()},
    "weekly_offsets": lambda: {name: offsets(value for lesson in found for value in (lesson.start, lesson.end))
                               for name, found in four_mondays().items()},
    "weekly_last_day": last_day,
    "weekly_clash": all_or_nothing,
    "weekly_free": lambda: gaps(tiple_tuesdays(), "mateo", "2026-06-09", 60, until=date(2026, 6, 23)),
    "weekly_free_shorter": lambda: gaps(tiple_tuesdays(), "mateo", "2026-06-09", 60, until=date(2026, 6, 22)),
    "weekly_free_or_off": lambda: [gaps(school(("mateo", "Trip to Cali", "2026-06-23")), "mateo", "2026-06-09", 60,
                                        until=date(2026, 6, day)) for day in (22, 23)],
    "weekly_free_offsets": lambda: gap_offsets(tiple_tuesdays(), "mateo", "2026-06-09", 60, until=date(2026, 6, 23)),
    # Reminders.
    "reminders": lambda: {booking.title: moment(send_at) for send_at, booking in mailed(busy_week(), *TWO_DAYS)},
    "reminders_borders": lambda: [before_and_after(at(border)) for border in (
        "2026-06-09T18:00+09:00", "2026-06-09T12:00+00:00", "2026-06-09T23:00+00:00")],  # 17:45 in Kathmandu at 12:00.
    "reminders_offsets": send_offsets,
    "reminders_day_off": day_off_clocks,
    "reminders_one_teacher": lambda: {teacher: one_teacher(teacher) for teacher in ("mateo", "haruka")},
    "reminders_order": in_order,
    # Payroll.
    "hours_evening": lambda: payroll(("esi", "Balafon with Kim", "2026-06-09T20:00+00:00", "2026-06-09T21:15+00:00")),
    "hours_early": lambda: payroll(("haruka", "Koto with Eli", "2026-06-09T06:15+09:00", "2026-06-09T07:00+09:00")),
    "hours_whole_month": lambda: payroll(LEA, IVAN, NOA, REX),
}
