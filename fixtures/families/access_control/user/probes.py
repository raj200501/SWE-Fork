"""How the user tries things out, with the club from the example file."""


def club():
    return load("accessdesk.desk").load_desk(WORKSPACE + "/data/club.json")


def helper_role():
    """Ted gets a new role that includes the one of the coaches."""
    desk = club()
    desk.roles.define("helper", [], ["coach"])
    desk.people.add(load("accessdesk.people").Person("ted", "Ted Marsh", "helper"))
    report = observe(load("accessdesk.actions").download, desk, "ted", 101)
    return {"value": report["value"][0]} if "value" in report else report


def file_names(login, folder):
    report = observe(load("accessdesk.export").export_folder, club(), login, folder)
    if "value" in report:
        report = {"value": sorted(name for name, _ in report["value"] if name != "INDEX.txt")}
    return report


def overview():
    """The case from the report: first three downloads by Mira, then one by Anouk."""
    desk = club()
    for login, number in (("mira", 101), ("mira", 102), ("mira", 103), ("anouk", 101)):
        load("accessdesk.actions").download(desk, login, number)
    return observe(load("accessdesk.activity").downloads_by_person, desk)


PROBES = {
    "read": lambda: observe(load("accessdesk.reader").read_document, club(), "anouk", 101),
    "read_suspended": lambda: observe(load("accessdesk.reader").read_document, club(), "jonas", 101),
    "helper_role": helper_role,
    "export": lambda: file_names("mira", "training"),
    "export_own": lambda: file_names("jonas", "training"),
    "overview": overview,
}
