"""SWEFORK-CANARY-bfd8ffdc-notification_router

Each probe makes up some residents, lets the package send them something and returns what is on the outbox then.
"""
from datetime import date, datetime, time

NOON, LATE = datetime(2026, 9, 17, 12, 0), datetime(2026, 9, 17, 23, 5)
SUNDAY = datetime(2026, 9, 20, 16, 0)
NIGHT = (time(21, 30), time(6, 30))  # Quiet hours.
NAMES = ("ruth", "tomas", "yael", "bruno", "kofi", "lena", "omar")  # Their phone numbers end in 0140, 0141 and so on.

PARTY, LIFT, BILL = ("events", "Street party"), ("repairs", "Lift repaired"), ("rent", "Heating bill")
SMOKE, BREAK_IN = ("security", "Smoke in the cellar", "critical"), ("security", "Break-in at number 9", "critical")
LONG = "Please do not leave prams or bikes in the staircase. " * 7


def person(name, *opted_out, quiet=None, **contact):
    """Somebody with an email address, a phone number and one device, if nothing else is given."""
    usual = {"email": f"{name}@example.org", "phone": f"+1 202 555 {140 + NAMES.index(name):04}",
             "devices": [f"{name}-phone"]}
    preferences = load("notify.preferences").Preferences(set(opted_out), quiet)
    return load("notify.people").Person(name, name.title(), **(usual | contact), preferences=preferences)


def notice(topic, title, level="info", text="Ask in the office."):
    return load("notify.notices").Notice(topic, title, text, level)


def booking(room, starts, first, *queue):
    return load("notify.bookings").Booking(room, starts, first, list(queue))


def run(calls):
    """Makes all calls on one new outbox. Each has the name of a function and what comes after the outbox."""
    outbox, returned = load("notify.outbox").Outbox(), []
    for name, *args in calls:
        module, _, function = name.partition(".")
        report = observe(lambda: getattr(load("notify." + module), function)(outbox, *args))
        returned.append(report.get("value", report))
    return returned, outbox


def held(outbox):
    """Who did not get what on which channel, and why. The reason may be a text or an enum."""
    def field(entry, name):
        value = entry[name] if isinstance(entry, dict) else getattr(entry, name)
        return getattr(value, "value", value)
    return sorted([field(one, "person_id"), field(one, "channel"), field(one, "notice").title, field(one, "reason")]
                  for one in getattr(outbox, "held", ()))


def who(*calls):
    """Which addresses got something, no matter in how many deliveries, and who did not."""
    returned, outbox = run(calls)
    sent = sorted([delivery.channel, address] for delivery in outbox.sent for address in delivery.to)
    return {"returned": returned, "outbox": {"sent": sent, "held": held(outbox)}}


def what(*calls):
    """The deliveries with everything that is in them."""
    returned, outbox = run(calls)
    sent = [[delivery.channel, sorted(delivery.to), delivery.content, str(delivery.at)] for delivery in outbox.sent]
    return {"returned": returned, "sent": sent}


def pushes(*calls):
    return who(*(("push.send_push", *call) for call in calls))


def emails(*calls):
    return who(*(("mail.send_email", *call) for call in calls))


def texts(people, message, at):
    return who(("sms.text_people", people, message, at))


def reminders():
    """Yael's booking is hours away, Bruno's has begun, and Kofi has no device."""
    day = datetime(2026, 9, 17)
    return what(("bookings.remind", [
        booking("Sauna", day.replace(hour=12, minute=45), person("ruth")),
        booking("Roof terrace", day.replace(hour=16), person("yael")),
        booking("Sewing room", day.replace(hour=12, minute=10), person("tomas")),
        booking("Sauna", day.replace(hour=11, minute=30), person("bruno")),
        booking("Sewing room", day.replace(hour=12, minute=30), person("kofi", devices=[]))], NOON))


def early_reminders():
    """Omar's quiet hours are over when his booking starts, but not yet when he would be reminded."""
    day = datetime(2026, 9, 18, 6)
    return who(("bookings.remind", [
        booking("Sauna", day.replace(hour=7), person("omar", quiet=NIGHT)),
        booking("Sewing room", day.replace(minute=45), person("ruth", "bookings")),
        booking("Roof terrace", day.replace(minute=50), person("tomas", "events"))], day.replace(minute=15)))


def queue():
    """Who has the sewing room after each of three cancellations. The first one is in Tomas's quiet hours."""
    outbox, steps = load("notify.outbox").Outbox(), []
    sewing = booking("Sewing room", SUNDAY, person("ruth"), person("tomas", quiet=NIGHT), person("yael"))
    for at in (LATE, datetime(2026, 9, 18, 10), datetime(2026, 9, 18, 11)):
        steps.append([observe(load("notify.bookings").pass_on, outbox, sewing, at), sewing.person.id])
    return {"steps": steps, "last": [list(outbox.sent[-1].to), outbox.sent[-1].content]}


def edges():
    """Quiet hours that run past midnight, and quiet hours around lunchtime."""
    lena, omar = person("lena", quiet=(time(23, 15), time(5, 45))), person("omar", quiet=(time(12, 30), time(14, 0)))
    moments = [(lena, 23, 14), (lena, 23, 15), (lena, 5, 44), (lena, 5, 45),
               (omar, 12, 29), (omar, 12, 30), (omar, 13, 59), (omar, 14, 0)]
    return pushes(*((someone, notice(*BILL), datetime(2026, 9, 18, hour, minute)) for someone, hour, minute in moments))


def settings():
    page, ruth = load("notify.settings").settings_page, person("ruth", "events", "rent", quiet=NIGHT)
    moments = (datetime(2026, 9, 17, 21, 29), LATE, datetime(2026, 9, 18, 2, 40), datetime(2026, 9, 18, 6, 30))
    return {"page": page(ruth, NOON), "moon": [page(ruth, at)["moon"] for at in moments],
            "nothing chosen": page(person("yael"), LATE)}


def spelling():
    chosen = load("notify.preferences").Preferences()
    chosen.opt_out(" Events ")
    chosen.opt_out("RENT")
    chosen.opt_in("Rent")
    return {"opted_out": sorted(chosen.opted_out), "unknown": observe(chosen.opt_out, "gardening")}


def summaries(days, *calls):
    """The summaries of some days, each given as month and day."""
    _, outbox = run(calls)
    return [load("notify.summary").daily_summary(outbox, date(2026, *day)) for day in days]


def bundle(someone, at, *notices):
    """One email with several notices: its subject, and which of the notices are in the body."""
    returned, outbox = run([("mail.send_email", someone, list(notices), at)])
    sent = [[email.content["subject"], [one.title for one in notices if one.title in email.content["body"]]]
            for email in outbox.sent]
    return {"returned": returned, "sent": sent, "held": held(outbox)}


def long_texts(*wanted):
    """What goes out for a title and a total length."""
    return [what(("sms.text_people", [person("ruth")],
                  notice("repairs", title, text=LONG[:length - len(f"{title}: ")]), NOON))["sent"][0][2]["text"]
            for title, length in wanted]


PROBES = {
    "push": lambda: what(
        ("push.send_push", person("ruth", devices=["ruth-phone", "ruth-tablet"]),
         notice("repairs", "No water", "warning", "Until four."), NOON),
        ("push.send_push", person("tomas"), notice(*SMOKE, "Please leave the house."), NOON),
        ("push.send_push", person("yael", devices=[]), notice(*LIFT), NOON)),
    "push_unaffected": lambda: pushes(
        (person("ruth", "rent", "events"), notice(*LIFT), NOON),
        (person("tomas", quiet=NIGHT), notice(*PARTY), NOON),
        (person("yael"), notice(*PARTY), LATE)),
    "reminders": reminders,
    "queue": queue,
    "settings": settings,
    "spelling": spelling,
    "summary": lambda: summaries(
        [(9, 16), (9, 17), (9, 18)],
        ("push.send_push", person("ruth", devices=["ruth-phone", "ruth-tablet"]), notice(*LIFT), NOON),
        ("push.send_push", person("yael"), notice(*PARTY), LATE),
        ("screens.show", "C", [notice(*PARTY), notice(*LIFT)], NOON),
        ("push.send_push", person("yael"), notice(*PARTY), datetime(2026, 9, 18, 0, 10))),
    "ticker": lambda: load("notify.screens").ticker([notice(*LIFT), notice(*PARTY)]),

    "email": lambda: what(
        ("mail.send_email", person("ruth"), notice(*LIFT, "warning", "It runs again."), NOON)),
    "email_no_address": lambda: what(("mail.send_email", person("tomas", email=None), notice(*LIFT), NOON)),

    "email_opted_out": lambda: emails(
        (person("ruth", "events", "rent"), notice(*PARTY), NOON),
        (person("ruth", "events", "rent"), notice(*LIFT), NOON)),
    "email_quiet": lambda: emails(
        (person("tomas", quiet=NIGHT), notice(*LIFT), LATE), (person("yael"), notice(*LIFT), LATE)),
    "email_critical": lambda: emails((person("bruno", quiet=NIGHT), notice(*SMOKE), LATE)),
    "push_held": lambda: pushes(
        (person("bruno", "events"), notice(*PARTY), NOON),
        (person("kofi", quiet=NIGHT, devices=["kofi-phone", "kofi-tablet"]), notice(*LIFT), LATE),
        (person("lena"), notice(*LIFT), LATE)),
    "push_critical": lambda: pushes((person("kofi", quiet=NIGHT), notice(*SMOKE), LATE)),
    "edges": edges,
    "both_reasons": lambda: pushes((person("omar", "events", quiet=NIGHT), notice(*PARTY), LATE)),
    "early_reminders": early_reminders,
    "free_room": lambda: who(
        ("bookings.pass_on", booking("Sewing room", SUNDAY, person("ruth"), person("lena", quiet=NIGHT)), LATE),
        ("bookings.pass_on", booking("Roof terrace", SUNDAY, person("ruth"), person("omar", "bookings")), NOON)),

    "bundle": lambda: what(("mail.send_email", person("ruth"), [
        notice(*PARTY, text="On Saturday at six."), notice(*LIFT, text="It runs again."),
        notice(*BILL, text="You get some money back.")], NOON)),
    "bundle_order": lambda: what(("mail.send_email", person("tomas"), [
        notice("events", "A", "info", "1"), notice("repairs", "B", "warning", "2"),
        notice("security", "C", "critical", "3"), notice("rent", "D", "warning", "4"),
        notice("repairs", "E", "critical", "5"), notice("rent", "F", "info", "6")], NOON)),
    "bundle_single": lambda: what(
        ("mail.send_email", person("ruth"), [notice(*LIFT, text="It runs again.")], NOON),
        ("mail.send_email", person("ruth"), notice(*PARTY, text="On Saturday at six."), NOON)),
    "bundle_empty": lambda: what(("mail.send_email", person("ruth"), [], NOON)),
    "bundle_opted_out": lambda: bundle(
        person("yael", "events", quiet=NIGHT), NOON, notice(*LIFT), notice(*PARTY), notice(*SMOKE)),
    "bundle_one_left": lambda: what(("mail.send_email", person("bruno", "events", "rent"), [
        notice(*PARTY), notice(*LIFT, text="It runs again."), notice(*BILL)], NOON)),
    "bundle_night": lambda: bundle(person("kofi", "events", quiet=NIGHT), LATE, notice(*SMOKE), notice(*PARTY)),

    "texts": lambda: what(("sms.text_people", [
        person("ruth"), person("yael", phone=None), person("bruno", email=None, devices=[])],
        notice(*PARTY, text="On Saturday at six."), NOON)),
    "texts_nobody": lambda: what(
        ("sms.text_people", [person("yael", phone=None)], notice(*PARTY), NOON),
        ("sms.text_people", [], notice(*PARTY), NOON)),
    "texts_held": lambda: texts(
        [person("ruth", "events"), person("yael"), person("tomas", quiet=NIGHT), person("bruno", "rent")],
        notice(*PARTY), LATE),
    "texts_all_held": lambda: texts([person("ruth", "repairs"), person("tomas", quiet=NIGHT)], notice(*LIFT), LATE),
    "texts_warning": lambda: texts(
        [person("lena", quiet=NIGHT), person("omar")], notice("security", "New front door keys", "warning"), LATE),
    "texts_other_topic": lambda: texts(
        [person("lena", quiet=NIGHT), person("omar")], notice("repairs", "Burst pipe", "critical"), LATE),
    "texts_alarm_opted_out": lambda: texts(
        [person("ruth", "security"), person("tomas", "security", quiet=NIGHT), person("yael")],
        notice(*BREAK_IN), LATE),
    "texts_alarm": lambda: texts(
        [person("kofi", quiet=NIGHT), person("omar"), person("lena", "events", quiet=NIGHT)], notice(*BREAK_IN), LATE),
    "texts_alarm_all_asleep": lambda: texts(
        [person("kofi", quiet=NIGHT), person("lena", quiet=NIGHT)], notice(*SMOKE), datetime(2026, 9, 18, 3, 20)),
    "texts_long": lambda: long_texts(("Staircase", 161), ("Fire escape", 300)),
    "texts_fit": lambda: long_texts(("Staircase", 160)),
    "texts_shared": lambda: texts(
        [person("ruth", phone="+1 202 555 0199"), person("tomas"), person("yael", phone="+1 202 555 0199")],
        notice(*PARTY), NOON),

    "midnight": lambda: summaries(
        [(9, 30), (10, 1)],
        ("push.send_push", person("ruth"), notice(*LIFT), datetime(2026, 9, 30, 18)),
        ("screens.show", "A", [notice(*PARTY)], datetime(2026, 10, 1)),
        ("screens.show", "B", [notice(*PARTY)], datetime(2026, 10, 1))),
    "last_moment": lambda: summaries(
        [(10, 4), (10, 5), (10, 6)],
        ("screens.show", "A", [notice(*PARTY)], datetime(2026, 10, 5)),
        ("push.send_push", person("ruth"), notice(*LIFT), datetime(2026, 10, 5, 23, 59, 59, 700_000))),
}
