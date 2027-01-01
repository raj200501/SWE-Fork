"""SWEFORK-CANARY-7b1e0c52-5d0f-4f5b-9a3e-helpdesk-portal

Each probe builds its own data, uses only documented functions and returns what it saw.
"""
import csv
import io
from datetime import date, datetime, timedelta

MAY = datetime(2026, 5, 11, 8, 0)


def talk(*lines, start=MAY):
    """Messages one minute apart. A line that starts with ! becomes an internal note."""
    Message = load("helpdesk.models").Message
    made = []
    for index, line in enumerate(lines):
        kind = "note" if line.startswith("!") else "reply"
        author, body = line.removeprefix("!").split(": ", 1)
        made.append(Message(author, body, start + timedelta(minutes=index), kind))
    return made


def desk(*tickets, managed=False):
    """A store with one customer. Each ticket is (id, subject, messages[, status])."""
    models, storage = load("helpdesk.models"), load("helpdesk.store")
    store = storage.Store()
    store.add_customer(models.Customer("k7", "Rosa Quist", managed))
    for number, subject, messages, *status in tickets:
        store.add_ticket(models.Ticket(number, "k7", subject, status[0] if status else "open", list(messages)))
    return store


def thread(store, *args, **kwargs):
    return observe(load("helpdesk.thread").render_thread, store, *args, **kwargs)


def digest(store, day=date(2026, 5, 11)):
    return observe(load("helpdesk.digest").build_digest, store, "k7", day)


def blocks(report):
    """The email as {ticket line: [message lines]}, so that the order of tickets does not matter."""
    if "value" not in report:
        return report
    found, current = {}, None
    for line in report["value"].splitlines():
        if line.startswith("#"):
            current = found.setdefault(line, [])
        elif line.startswith("- ") and current is not None:
            current.append(line)
    return {"value": found}


BADGE = (41, "Badge reader offline", ["Rosa: The reader at gate B is dark.", "Kim: We are on our way."])
PUMP = (42, "Pump is loud", ["Rosa: It rattles since Friday.", "!Kim: Bearing is worn, budget approved.",
                             "Kim: A technician comes by tomorrow."])
LONG = [f"Rosa: Reading {n}" for n in range(1, 13)]


def made(ticket):
    return (ticket[0], ticket[1], talk(*ticket[2]), *ticket[3:])


def mixed_thread():
    """Nine replies with three notes in between."""
    lines = [f"Rosa: Step {n}" for n in range(1, 10)]
    for position in (1, 4, 8):
        lines.insert(position, f"!Kim: Hidden {position}")
    return desk((50, "Long story", talk(*lines)))


def shuffled():
    first, second, third = talk("Rosa: one", "Kim: two", "Rosa: three")
    return desk((43, "Order", [third, first, second]))


def two_days():
    late = talk("Rosa: Still dark today.", start=MAY + timedelta(days=1))
    return desk((41, "Badge reader offline", talk(*BADGE[2]) + late),
                (44, "Parking permit", talk("Rosa: Mine has expired.", "Kim: Sent you a new one.")),
                (45, "Old lamp", talk("Rosa: It flickers.", start=MAY - timedelta(days=3))))


def with_notes(managed):
    return desk(made(PUMP), (46, "Spare keys", talk("!Kim: Lost two of them, tell nobody.")), made(BADGE),
                managed=managed)


def rows(store):
    report = observe(load("helpdesk.export").export_csv, store)
    return {"value": list(csv.reader(io.StringIO(report["value"])))} if "value" in report else report


def first_line(report):
    return {"value": report["value"].splitlines()[:1]} if "value" in report else report


def headings(report):
    if "value" not in report:
        return report
    return {"value": [line for line in report["value"].splitlines() if line.startswith("#")]}


PROBES = {
    # The repository as it was.
    "list": lambda: observe(load("helpdesk.listing").ticket_list, desk(made(BADGE)), "k7"),
    "list_comma": lambda: observe(load("helpdesk.listing").ticket_list,
                                  desk((47, "Desk, chair and lamp", talk("Rosa: All gone."))), "k7"),
    "search_subject": lambda: observe(load("helpdesk.search").search_tickets, two_days(), "k7", "PERMIT"),
    "export": lambda: observe(load("helpdesk.export").export_csv, two_days()),
    "unknown_ticket": lambda: observe(desk().ticket, 404),
    "initials": lambda: observe(load("helpdesk.text").initials, "rosa maria quist"),
    # Thread page.
    "thread": lambda: thread(desk(made(BADGE)), 41),
    "thread_sorted": lambda: thread(shuffled(), 43),
    "thread_unknown": lambda: thread(desk(made(BADGE)), 404),
    "page_2": lambda: thread(desk((48, "Meter", talk(*LONG))), 48, page=2, per_page=5),
    "page_default": lambda: thread(desk((48, "Meter", talk(*LONG))), 48),
    "page_exact_fit": lambda: thread(desk((48, "Meter", talk(*LONG))), 48, page=1, per_page=12),
    "page_missing": lambda: [thread(desk((48, "Meter", talk(*LONG))), 48, page=p, per_page=5) for p in (0, 4)],
    # Internal notes.
    "notes_thread": lambda: thread(desk(made(PUMP)), 42),
    "notes_pages": lambda: [thread(mixed_thread(), 50, page=p, per_page=4) for p in (1, 3)],
    "notes_list": lambda: observe(load("helpdesk.listing").ticket_list, desk(
        (51, "Gate code", talk("Rosa: Which one is it?", "!Kim: Never tell, it is 4711."))), "k7"),
    "notes_search": lambda: observe(load("helpdesk.search").search_tickets, desk(
        made(PUMP), (52, "Second pump", talk("Rosa: The bearing squeaks."))), "k7", "bearing"),
    # Daily email.
    "digest": lambda: blocks(digest(two_days())),
    "digest_next_day": lambda: blocks(digest(two_days(), date(2026, 5, 12))),
    "digest_first_line": lambda: first_line(digest(two_days())),
    "digest_first_line_quiet": lambda: first_line(digest(two_days(), date(2026, 6, 1))),
    "digest_notes": lambda: blocks(digest(with_notes(managed=False))),
    "digest_notes_text": lambda: digest(with_notes(managed=False)),
    "digest_managed": lambda: blocks(digest(with_notes(managed=True))),
    "digest_order": lambda: headings(digest(desk(
        (53, "Solved late", talk("Rosa: Thanks!", start=MAY + timedelta(hours=5)), "solved"),
        (54, "Still open", talk("Rosa: Any news?", start=MAY + timedelta(hours=1))),
        (55, "Solved early", talk("Rosa: Works.", start=MAY), "solved")))),
    # CSV file.
    "csv_comma": lambda: rows(desk((56, "Desk, chair and lamp", talk("Rosa: All gone.")))),
    "csv_quotes": lambda: rows(desk((57, 'Sign says "closed", why?', []))),
}
