"""SWEFORK-CANARY-3c4dd1a5-access_control

Every probe sets up a desk of its own, lets people do things there and lists how that went.
"""
import base64
import json
import tempfile
from datetime import date

ROLES = [("visitor", []), ("reader", ["read"]), ("helper", ["read", "download"]),
         ("chief", ["read", "download", "remove"])]
# Sorted by login, by name or by the order in which they are added, these people come out differently.
PEOPLE = {"skov": ("Ruta Skov", "chief"), "aho": ("Emil Aho", "helper"), "reyes": ("Omar Reyes", "helper"),
          "lund": ("Pia Lund", "reader"), "quill": ("Zoe Quill", "visitor")}
# The same goes for the documents in "house", sorted by number, by title or by date. There is none in "attic".
PAPERS = [(311, "Harbour fees", "money", "skov", "2026-02-10", "Berth A: 40 €\nBerth B: 55 €"),
          (312, "Slipway rules", "house", "lund", "2026-05-02", "No parking, please."),
          (313, "Key list", "house", "aho", "2026-01-21", "Shed: Omar\nGate: Pia"),
          (314, "Winter storage", "house", "skov", "2026-04-11", "Boats come out in October.", "quill"),
          (315, "Petty cash", "money", "reyes", "2026-03-30", "12 € are left.")]


def person(login, status="active", role=None):
    name, usual = PEOPLE[login]
    return load("accessdesk.people").Person(login, name, role or usual, status)


def harbour(suspended=None, away=None, roles=(), papers=(), **jobs):
    """A desk with five people and five documents. lund="chief" gives Pia Lund another role than usual."""
    desk, Document = load("accessdesk.desk").Desk(), load("accessdesk.documents").Document
    for role in [*ROLES, *roles]:
        desk.roles.define(*role)
    for login in PEOPLE:
        status = "suspended" if login == suspended else "away" if login == away else "active"
        desk.people.add(person(login, status, jobs.get(login)))
    for number, title, folder, owner, added, text, *shared in [*PAPERS, *papers]:
        desk.documents.add(Document(number, title, folder, owner, date.fromisoformat(added), text, set(shared)))
    return desk


def pair(login, **kwargs):
    """Two desks that differ in one thing: at the second one, this person is suspended."""
    return [harbour(**kwargs), harbour(suspended=login, **kwargs)]


# Steps: what people do at a desk. Each gives {"value": ...} or {"raised": "name of the error"}.

def call(module, name, *args):
    return observe(getattr(load("accessdesk." + module), name), *args)


def change(report, how):
    return {"value": how(report["value"])} if "value" in report else report


def as_text(data):
    """Bytes as text. Anything else is marked, so that it cannot pass for bytes."""
    return base64.b64decode(data["$bytes"]).decode() if isinstance(data, dict) else {"not bytes": data}


def read(desk, login, number):
    return call("reader", "read_document", desk, login, number)


def download(desk, login, number):
    return change(call("actions", "download", desk, login, number), lambda file: [file[0], as_text(file[1])])


def remove(desk, login, number):
    return call("actions", "remove", desk, login, number)


def share(desk, login, number, other):
    return call("sharing", "share", desk, login, number, other)


def received(desk, login):
    return call("sharing", "received", desk, login)


def browse(desk, login, folder):
    return call("browse", "browse", desk, login, folder)


def titles(desk, login, folder):
    return change(browse(desk, login, folder), lambda rows: [row["title"] for row in rows])


def who_may(desk, action, number):
    return call("permissions", "who_may", desk, action, number)


def export(desk, login, folder):
    """The exported documents without the index. Sorted by name, because nobody may have talked about the order."""
    return change(call("export", "export_folder", desk, login, folder),
                  lambda files: sorted([name, as_text(data)] for name, data in files if name != "INDEX.txt"))


def export_names(desk, login, folder):
    """Only the names of the exported documents, in the order in which they come."""
    return change(call("export", "export_folder", desk, login, folder),
                  lambda files: [name for name, _ in files if name != "INDEX.txt"])


def lines_of(data):
    """The lines of the index. Nobody said whether it has to be text or bytes."""
    return (as_text(data) if isinstance(data, dict) else data).splitlines()


def index(desk, login, folder):
    """The name of the very first file, and the lines in it."""
    return change(call("export", "export_folder", desk, login, folder),
                  lambda files: [files[0][0], sorted(lines_of(files[0][1]))])


def mentioned(desk, login, folder):
    """Every document that the export gives away, as a file or as a line of the index."""
    def names(files):
        listed = [line for name, data in files if name == "INDEX.txt" for line in lines_of(data)]
        return sorted({name for name, _ in files if name != "INDEX.txt"}.union(listed))
    return change(call("export", "export_folder", desk, login, folder), names)


def journal(desk):
    return [[entry.login, entry.action, entry.number] for entry in desk.journal.entries]


def readers(desk, number):
    """With whom a document is shared."""
    return sorted(desk.documents.get(number).shared_with)


STEPS = {step.__name__: step for step in (read, download, remove, share, received, browse, titles, who_may, export,
                                          export_names, index, mentioned, journal, readers)}


def play(desk, *steps):
    """Take steps such as ("read", "lund", 311) at one desk and list what each of them gave."""
    return [STEPS[name](desk, *args) for name, *args in steps]


def ends(desk, *steps):
    """The same, but only how each step ended: "done" or the name of the error.

    Used where the question is whether somebody may do something. What comes out is checked elsewhere.
    """
    return [seen.get("raised", "done") if isinstance(seen, dict) else seen for seen in play(desk, *steps)]


def both(login, *steps, **kwargs):
    """How the same steps end at each desk of a pair."""
    return [ends(desk, *steps) for desk in pair(login, **kwargs)]


# Longer probes.

def suspended_for_a_while():
    """The status changes at one and the same desk."""
    desk, seen = harbour(), []
    for status in ("active", "suspended", "active"):
        desk.people.add(person("aho", status))
        seen += ends(desk, ("browse", "aho", "house"))
    return seen


def included():
    desk = harbour(lund="steward")
    desk.roles.define("cleaner", ["remove"])
    desk.roles.define("steward", [], includes=["cleaner", "helper"])
    return ends(desk, ("download", "lund", 311), ("remove", "lund", 311), ("remove", "reyes", 313))


def from_file():
    """A keeper may read and, because of the included role, download. A scribe may only download."""
    data = {"roles": [{"name": "scribe", "actions": ["download"]},
                      {"name": "keeper", "actions": ["read"], "includes": ["scribe"]}],
            "people": [{"login": "moss", "name": "Ivy Moss", "role": "keeper"},
                       {"login": "bond", "name": "Lars Bond", "role": "scribe"},
                       {"login": "hart", "name": "Nora Hart", "role": "keeper"}],
            "documents": [{"number": 41, "title": "Crane", "folder": "yard", "owner": "hart", "added": "2026-06-01",
                           "text": "At most 2 t."}]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as handle:
        json.dump(data, handle)
        handle.flush()
        desk = load("accessdesk.desk").load_desk(handle.name)
    return ends(desk, ("read", "moss", 41), ("download", "moss", 41), ("read", "bond", 41), ("download", "bond", 41))


def downloads(*logins):
    desk = harbour()
    for login in logins:
        desk.journal.add(login, "download", 311)
    desk.journal.add("lund", "remove", 312)
    return call("activity", "downloads_by_person", desk)


def newest_entries():
    desk = harbour()
    for login, number in (("aho", 311), ("lund", 312), ("skov", 313)):
        desk.journal.add(login, "download", number)
    return change(observe(desk.journal.latest, 2), lambda rows: [[row["login"], row["number"]] for row in rows])


STEWARD = {"roles": [("steward", [], ["helper"])]}
LEVELS = [("third", ["read"], ["helper"]), ("second", [], ["third"]), ("first", ["remove"], ["second"])]
BACKWARDS = [("first", [], ["second"]), ("second", ["read"], ["third"]), ("third", ["download"])]
BOATS = [(316, "Boat names", "house", "quill", "2026-03-03", "Heron, Otter, Pike"),
         (317, "Old photos", "loft", "quill", "2026-03-04", "See the blue box.")]

PROBES = {
    # The repository as it was.
    "download": lambda: play(harbour(), ("download", "reyes", 311), ("journal",)),
    "download_own": lambda: play(harbour(), ("download", "lund", 312)),
    "refused": lambda: ends(harbour(), ("download", "lund", 311), ("remove", "aho", 315),
                            ("share", "skov", 315, "quill"), ("journal",)),
    "remove": lambda: play(harbour(), ("remove", "skov", 315), ("titles", "reyes", "money"), ("journal",)),
    "browse": lambda: play(harbour(), ("browse", "lund", "house"), ("titles", "quill", "house")),
    "share": lambda: play(harbour(), ("share", "skov", 311, "quill"), ("received", "quill"),
                          ("titles", "quill", "money")),
    "contact_page": lambda: [entry.name for entry in harbour(suspended="aho").people.everyone()],
    "while_away": lambda: play(harbour(away="reyes"), ("download", "reyes", 311), ("titles", "reyes", "money"),
                               ("share", "reyes", 315, "quill"), ("received", "reyes")),
    "owner_is_suspended": lambda: play(harbour(suspended="aho"), ("browse", "lund", "house"),
                                       ("download", "reyes", 313)),
    "downloads_in_line": lambda: downloads("aho", "aho", "skov"),
    "downloads_mixed": lambda: downloads("lund", "skov", "reyes", "skov", "aho", "reyes", "skov", "aho",
                                         "reyes", "reyes"),
    "newest_entries": newest_entries,
    # Reading a document.
    "read": lambda: play(harbour(), ("read", "lund", 311), ("read", "quill", 314)),
    "read_owner_is_suspended": lambda: play(harbour(suspended="aho"), ("read", "lund", 313)),
    "read_errors": lambda: ends(harbour(), ("read", "quill", 311), ("read", "lund", 999), ("read", "nobody", 311)),
    "read_journal": lambda: ends(harbour(), ("download", "reyes", 311), ("read", "reyes", 311), ("journal",)),
    # Suspended people.
    "blocked_read": lambda: both("aho", ("read", "aho", 311)),
    "blocked_read_own": lambda: both("aho", ("read", "aho", 313)),
    "blocked_unknown": lambda: both("aho", ("read", "aho", 999)),
    "blocked_download": lambda: both("aho", ("download", "aho", 311), ("journal",)),
    "blocked_download_own": lambda: both("aho", ("download", "aho", 313)),
    "blocked_remove": lambda: both("skov", ("remove", "skov", 315), ("download", "reyes", 315)),
    "blocked_browse": suspended_for_a_while,
    "blocked_browse_empty": lambda: both("aho", ("browse", "aho", "attic")),
    "blocked_share": lambda: both("aho", ("share", "aho", 313, "quill"), ("share", "aho", 311, "quill"),
                                  ("share", "aho", 999, "quill"), ("readers", 313)),
    # Zoe Quill has received a document, Emil Aho has not.
    "blocked_received": lambda: both("quill", ("received", "quill")) + both("aho", ("received", "aho")),
    "blocked_who_may": lambda: [play(desk, ("who_may", "download", 313)) for desk in pair("aho")],
    "blocked_included_role": lambda: both("lund", ("download", "lund", 311), ("read", "lund", 311),
                                          lund="steward", **STEWARD),
    "blocked_export": lambda: both("aho", ("export", "aho", "money")),
    "blocked_export_empty": lambda: ends(harbour(suspended="aho"), ("export", "aho", "attic")),
    "blocked_export_own": lambda: play(harbour(suspended="aho"), ("export_names", "aho", "house")),
    # Roles that include others, and who may do what.
    "included": included,
    "several_levels": lambda: ends(harbour(quill="first", roles=LEVELS), ("download", "quill", 315),
                                   ("remove", "quill", 315)),
    "any_order": lambda: ends(harbour(quill="first", roles=BACKWARDS), ("read", "quill", 311),
                              ("download", "quill", 311), ("remove", "quill", 311)),
    "from_file": from_file,
    # The first list has somebody who only got the document shared, the second one somebody who only owns it.
    "who_may": lambda: play(harbour(aho="steward", **STEWARD), ("who_may", "read", 314), ("who_may", "download", 312),
                            ("who_may", "remove", 314)),
    # Export.
    "export": lambda: play(harbour(), ("export", "reyes", "house")),
    "export_left_out": lambda: play(harbour(), ("export", "lund", "house"), ("export", "quill", "house")),
    "export_included_role": lambda: play(harbour(lund="steward", **STEWARD), ("export", "lund", "money")),
    "export_journal": lambda: ends(harbour(), ("download", "reyes", 311), ("export", "reyes", "house"), ("journal",)),
    "export_order": lambda: play(harbour(), ("export_names", "reyes", "house")),
    "index": lambda: play(harbour(), ("index", "reyes", "house"), ("index", "lund", "house")),
    "own_visitor": lambda: play(harbour(suspended="quill", papers=BOATS), ("export_names", "quill", "house")),
    "own_index": lambda: play(harbour(suspended="aho"), ("mentioned", "aho", "house")),
}
