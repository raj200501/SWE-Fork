"""What the user does to try the result out. Uses the sample data the user can see."""
from datetime import UTC, date, datetime

at = datetime.fromisoformat


def sample():
    return load("slots.files").load_schedule(WORKSPACE + "/data/school.json")


def free(teacher, day, minutes):
    return load("slots.free").free_slots(sample(), teacher, day, minutes)


def in_utc(moment):
    return f"{moment.astimezone(UTC):%H:%M}"


def offsets(pairs):
    """Every offset that occurs in the times, each one once."""
    return sorted({moment.strftime("%z") for pair in pairs for moment in pair})


def weekly():
    lessons = sample().add_weekly("kofi", "Drums with Ada", at("2026-05-12T10:00+00:00"), at("2026-05-12T11:00+00:00"),
                                  date(2026, 5, 26))
    return [f"{lesson.start:%Y-%m-%d}" for lesson in lessons]


def evening(start, end):
    """The reminders of one hour."""
    return load("slots.reminders").due_reminders(sample(), at(start), at(end))


PROBES = {
    "kofi_is_free": lambda: observe(lambda: [[in_utc(start), in_utc(end)] for start, end in
                                             free("kofi", date(2026, 5, 5), 60)]),
    "sunita_is_free": lambda: observe(lambda: offsets(free("sunita", date(2026, 5, 5), 60))),
    "weekly_lesson": lambda: observe(weekly),
    "kofi_is_reminded": lambda: observe(lambda: [booking.title for _, booking in
                                                 evening("2026-05-04T18:00+00:00", "2026-05-04T19:00+00:00")]),
    "sunita_has_a_day_off": lambda: observe(lambda: [send_at.isoformat() for send_at, _ in
                                                     evening("2026-10-19T12:00+00:00", "2026-10-19T13:00+00:00")]),
    "amina_in_may": lambda: observe(load("slots.payroll").month_hours, sample(), "amina", 2026, 5),
}
