"""What the user does to try the result out. Uses the sample data the user can see."""
import csv
import io
from datetime import date


def sample():
    return load("helpdesk.store").load_store(WORKSPACE + "/data/sample.json")


def long_ticket():
    models, store = load("helpdesk.models"), sample()
    base = store.ticket(2).messages[0]
    store.add_ticket(models.Ticket(9, "c1", "Long one", "open", [
        models.Message("Nora", f"Message {n}", base.sent.replace(minute=n)) for n in range(1, 13)]))
    return store


def comma_ticket():
    models, store = load("helpdesk.models"), sample()
    store.add_ticket(models.Ticket(8, "c1", "Red, green, blue"))
    report = observe(load("helpdesk.export").export_csv, store)
    return {"value": [len(row) for row in csv.reader(io.StringIO(report["value"]))]} if "value" in report else report


PROBES = {
    "open_ticket": lambda: observe(load("helpdesk.thread").render_thread, sample(), 2),
    "open_ticket_with_note": lambda: observe(load("helpdesk.thread").render_thread, sample(), 1),
    "second_page": lambda: observe(load("helpdesk.thread").render_thread, long_ticket(), 9, page=2),
    "email": lambda: observe(load("helpdesk.digest").build_digest, sample(), "c1", date(2026, 3, 4)),
    "email_managed": lambda: observe(load("helpdesk.digest").build_digest, sample(), "c2", date(2026, 3, 5)),
    "columns": comma_ticket,
}
