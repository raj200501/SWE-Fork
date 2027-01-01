"""What the user does to try the result out. Uses the residents from the sample file."""
from datetime import date, datetime

AFTERNOON = datetime(2026, 4, 1, 15, 0)


def residents():
    return load("notify.people").load_people(WORKSPACE + "/data/residents.json")


def notice(topic, title, text, level="info"):
    return load("notify.notices").Notice(topic, title, text, level)


def send_email(name, what, at=AFTERNOON):
    """The outbox after one email to one of the residents, and what the function returned."""
    outbox = load("notify.outbox").Outbox()
    returned = load("notify.mail").send_email(outbox, residents()[name], what, at)
    return outbox, returned


def invitation():
    return notice("events", "Summer party", "On June 20 in the yard. Bring a salad.")


def email():
    outbox, returned = send_email("piotr", notice("repairs", "Lift repaired", "It runs again."))
    return [returned, [[one.channel, list(one.to), one.content] for one in outbox.sent]]


def invited():
    """Who gets the invitation by email?"""
    boxes = [send_email(name, invitation())[0] for name in ("wanda", "piotr")]
    return [address for outbox in boxes for one in outbox.sent for address in one.to]


def waiting():
    """What is on the held list after the invitation for Wanda?"""
    def look(entry, name):
        value = entry[name] if isinstance(entry, dict) else getattr(entry, name)
        return getattr(value, "value", value)
    outbox, _ = send_email("wanda", invitation())
    return [[look(entry, "person_id"), look(entry, "reason")] for entry in outbox.held]


def bundle():
    outbox, _ = send_email("piotr", [
        notice("rent", "New bank account", "Please use it from May on."),
        notice("security", "Front door is broken", "Please use the back door.", "critical")])
    return [one.content for one in outbox.sent]


def text(what, at):
    outbox = load("notify.outbox").Outbox()
    returned = load("notify.sms").text_people(outbox, list(residents().values()), what, at)
    return [returned, [[one.channel, sorted(one.to), one.content] for one in outbox.sent]]


def summaries():
    outbox = load("notify.outbox").Outbox()
    load("notify.screens").show(outbox, "A", [invitation()], datetime(2026, 4, 2))
    return [load("notify.summary").daily_summary(outbox, date(2026, 4, day)) for day in (1, 2)]


PROBES = {
    "email": email,
    "invited": invited,
    "waiting": waiting,
    "bundle": bundle,
    "text": lambda: text(notice("repairs", "No water", "Until four in the afternoon."), AFTERNOON),
    "text_at_night": lambda: text(
        notice("security", "Break-in", "Please lock your doors.", "critical"), datetime(2026, 4, 1, 23, 30)),
    "summaries": summaries,
}
