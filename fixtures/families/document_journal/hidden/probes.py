"""SWEFORK-CANARY-6bd0d548-document_journal

A probe looks at cases that belong together. Every case builds its own project, calls documented functions in a row
and returns what it saw.
"""
import tempfile

MODULES = {"edit_line": "editing", "insert_lines": "editing", "remove_lines": "editing", "rename": "renaming",
           "tidy": "cleanup", "tick_off": "todo", "open_points": "todo", "undo": "undo", "replace_all": "replace"}

# Each document is (id, title, lines).
HIVES = ("hives", "Checking the hives", [
    "Open them on warm days only.",
    "Give a little smoke and wait.",
    "Count the frames with brood.",
    "Write the date on the lid."])
HONEY = ("honey", "Taking the honey", [
    "Wait until the cells are closed.",
    "Read [[Checking the hives]] before you start."])
WINTER = ("winter", "Through the winter", [
    "Feed them in September.",
    "In March, go on with [[Checking the hives]], and later with [[Taking the honey]]."])
SWARM = ("swarm", "Catching a swarm", [
    "TODO Borrow a ladder from Edith",
    "Put on the veil.",
    "TODO Buy a second box"])
PASTED = ("pasted", "Copied from a mail", ["Dear all,  ", "", "", "the extractor is back.", "  ", "", "Best wishes "])
CLEAN = ("clean", "Nothing wrong here", ["One.", "", "Two."])
EMPTY = ("empty", "Still empty", [])
FEEDING = ("feeding", "Food for the cold months", [
    "Mix two parts of sugar with one part of water.",
    "Keep the sugar dry, and never use brown sugar.",
    "A full box needs 7.5 kg of it, a small one 715 kg less."])
SHOPPING = ("shopping", "Things to buy", ["Sugar, 20 kg", "String and a new veil", "Labels from the cafe, ask for Jo"])
MITES = ("mites", "Small red guests", ["Look for varroa in July.", "No varroa, no treatment.", "Meet at the cafe."])
DIARY = ("diary", "What happened", ["First varroa of the year on May 9."])


def shelf(*documents, published=()):
    """A project with its own copies of these documents."""
    make, project = load("draftroom.document").Document, load("draftroom.project").Project()
    for document_id, title, lines in documents:
        project.add(make(document_id, title, list(lines), document_id in published))
    return project


def texts(project):
    """Every document as one list: its title and then its lines. Makes line breaks visible that are still in them."""
    return {document.id: [text.replace("\n", "\\n") for text in (document.title, *document.lines)]
            for document in project.documents()}


def changed(project, before):
    """The documents that are not as they were before."""
    now = texts(project)
    return {key: now.get(key) for key in before | now if now.get(key) != before.get(key)}


def entries(project):
    return [entry.action for entry in project.journal.entries]


def run(project, *calls):
    """Make the calls one after another and collect what they return or raise."""
    return [observe(getattr(load("draftroom." + MODULES[name]), name), project, *args) for name, *args in calls]


def after(project, *calls):
    """Make the calls. Shows their results and what they changed."""
    before = texts(project)
    return {"results": run(project, *calls), "changed": changed(project, before)}


def undone(project, *calls):
    """Make the calls and then a single undo. Shows the journal before the undo and what is still changed after it."""
    before = texts(project)
    run(project, *calls)
    journal = entries(project)
    run(project, ("undo",))
    return {"entries": journal, "changed": changed(project, before)}


def both_lists(project, *calls):
    """Make the calls. Shows the journal and the list of case changes."""
    run(project, *calls)
    return {"entries": entries(project), "case_changes": project.case_changes}


def read_text():
    document = load("draftroom.document").Document.from_text(
        "swarm", "Catching a swarm\nPut on the veil.\n\nBring a box.\n")
    return [document.title, document.lines]


def load_file():
    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8") as handle:
        handle.write("=== veil published\nThe veil\nWash it by hand.\n=== box\nA new box\n\nPaint it in spring.\n")
        handle.flush()
        project = load("draftroom.project").load_project(handle.name)
    return [[d.id, d.title, d.lines, d.published] for d in project.documents()]


def note(*lines):
    return load("draftroom.document").Document("note", "These four title words", list(lines))


def words(*lines):
    return load("draftroom.stats").word_count(note(*lines))


def minutes(*lines):
    return load("draftroom.stats").reading_minutes(note(*lines))


def cases(**looks):
    """Look at every case on its own, so that an error in one does not hide the others."""
    return lambda: {name: observe(look) for name, look in looks.items()}


PROBES = {
    # The repository as it was.
    "documents": cases(text=read_text, file=load_file),
    "edit": cases(
        undo=lambda: after(shelf(HIVES, HONEY), ("edit_line", "hives", 4, "Write down the weather."),
                           ("edit_line", "honey", 1, "Wait for a dry day."), ("undo",)),
        blank=lambda: after(shelf(HIVES), ("edit_line", "hives", 2, "")),
        same=lambda: undone(shelf(HIVES), ("edit_line", "hives", 1, "Open them at noon."),
                            ("edit_line", "hives", 2, "Give a little smoke and wait.")),
        case=lambda: undone(shelf(HIVES), ("edit_line", "hives", 3, "Count the frames with BROOD.")),
        errors=lambda: after(shelf(HIVES), ("edit_line", "hives", 0, "x"), ("edit_line", "hives", 5, "x"), ("undo",))),
    "rename": lambda: after(shelf(HIVES, HONEY, WINTER), ("rename", "hives", "A look inside")),
    "cleanup": cases(
        tidy=lambda: after(shelf(PASTED, CLEAN), ("tidy", "pasted"), ("tidy", "clean")),
        tick_off=lambda: after(shelf(SWARM), ("tick_off", "swarm", 3), ("tick_off", "swarm", 2), ("open_points",))),
    "outline": cases(
        headings=lambda: load("draftroom.outline").headings(
            note("# Fuel", "Use dry grass.", "#1 is best.", "# Putting it out")),
        contents=lambda: load("draftroom.outline").contents_line("Night walk", 12, 20)),
    "length": cases(
        words=lambda: words("", "Keep the lid  closed.", "", "It rains."),
        minutes=lambda: [minutes("", "bee " * 180), minutes("", "bee " * 181)]),
    # Whole lines.
    "insert": cases(
        middle=lambda: after(shelf(HIVES), ("insert_lines", "hives", 2, ["Put on the veil.", "", "Light the smoker."])),
        end=lambda: after(shelf(HONEY, EMPTY), ("insert_lines", "honey", 3, ["Close the lid."]),
                          ("insert_lines", "empty", 1, ["One.", "Two."]))),
    "remove": cases(
        several=lambda: after(shelf(HIVES), ("remove_lines", "hives", 2, 3)),
        single=lambda: after(shelf(HONEY), ("remove_lines", "honey", 2, 2), ("remove_lines", "honey", 1, 1))),
    "lines_missing": lambda: after(
        shelf(HONEY), ("insert_lines", "honey", 0, ["x"]), ("insert_lines", "honey", 4, ["x"]),
        ("remove_lines", "honey", 0, 1), ("remove_lines", "honey", 2, 3), ("remove_lines", "honey", 2, 1)),
    # One call, one entry, one undo.
    "undo_lines": cases(
        insert=lambda: undone(shelf(HIVES), ("insert_lines", "hives", 1, ["Put on the veil.", ""])),
        remove=lambda: undone(shelf(HIVES), ("remove_lines", "hives", 2, 4)),
        failed=lambda: undone(shelf(HIVES), ("insert_lines", "hives", 5, ["Go home."]),
                              ("remove_lines", "hives", 5, 6)),
        nothing=lambda: undone(shelf(HIVES), ("remove_lines", "hives", 1, 1), ("insert_lines", "hives", 1, []))),
    "undo_rename": cases(
        # The second call changes nothing.
        links=lambda: undone(shelf(HIVES, HONEY, WINTER), ("edit_line", "honey", 1, "Wait for a dry day."),
                             ("rename", "hives", "A look inside"), ("rename", "hives", "A look inside")),
        case=lambda: undone(shelf(HIVES, HONEY), ("rename", "hives", "Checking the Hives"))),
    "undo_cleanup": cases(
        tidy=lambda: undone(shelf(PASTED, CLEAN), ("tidy", "pasted"), ("tidy", "clean")),
        # After the first call, line 1 is not an open point any more.
        tick_off=lambda: undone(shelf(SWARM), ("tick_off", "swarm", 1), ("tick_off", "swarm", 1))),
    "undo_paste": cases(
        # Line 5 is there only if the text was cut. Its removal is taken back first, then the whole text.
        edit=lambda: undone(shelf(HIVES), ("edit_line", "hives", 4, "Write the date on the lid.\nClose it."),
                            ("remove_lines", "hives", 5, 5), ("undo",)),
        insert=lambda: undone(shelf(HIVES), ("insert_lines", "hives", 3, ["Look for the queen.\nDo not drop her."]))),
    "undo_replace": cases(
        two_documents=lambda: undone(shelf(FEEDING, HIVES, SHOPPING), ("replace_all", "kg", "pounds")),
        accent=lambda: undone(shelf(SHOPPING, MITES), ("replace_all", "cafe", "Café")),
        nothing=lambda: undone(shelf(HIVES, HONEY), ("rename", "honey", "Harvest"), ("replace_all", "wasp", "hornet")),
        titles=lambda: undone(shelf(HIVES, HONEY), ("replace_all", "hives", "boxes")),
        case=lambda: undone(shelf(MITES, HIVES, DIARY), ("replace_all", "varroa", "Varroa"))),
    # Texts with line breaks.
    "paste": cases(
        edit=lambda: after(shelf(HIVES), ("edit_line", "hives", 2, "Give a little smoke.\nWait for a minute.")),
        gap=lambda: after(shelf(HONEY), ("edit_line", "honey", 2, "Read this first:\n\nAlways wear gloves.")),
        insert=lambda: after(shelf(HONEY), ("insert_lines", "honey", 2, [
            "Take off your rings.\nPut on the gloves.", "", "Light the smoker."]))),
    # Find and replace.
    "replace": cases(
        several=lambda: after(shelf(FEEDING, HIVES, SHOPPING), ("replace_all", "sugar", "syrup")),
        plain_text=lambda: after(shelf(FEEDING), ("replace_all", "7.5 kg", "8 kg")),
        case=lambda: after(shelf(MITES, HIVES, DIARY), ("replace_all", "varroa", "Varroa")),
        titles=lambda: after(shelf(HIVES, HONEY, SWARM), ("replace_all", "hives", "boxes")),
        published=lambda: after(shelf(FEEDING, SHOPPING, published=["shopping"]), ("replace_all", "kg", "pounds"))),
    "replace_empty": lambda: after(shelf(FEEDING), ("replace_all", "", "x")),
    # Only upper and lower case.
    "case": cases(
        lists=lambda: both_lists(shelf(MITES, HIVES, DIARY), ("replace_all", "varroa", "Varroa")),
        and_more=lambda: both_lists(shelf(SHOPPING, MITES), ("replace_all", "varroa", "VARROA"),
                                    ("replace_all", "cafe", "Café"), ("replace_all", "Jo", "JO!"),
                                    ("replace_all", "veil", "Veil")),
        title=lambda: both_lists(shelf(MITES, HIVES), ("replace_all", "red guests", "Red Guests")),
        # Only the first call is in the journal, and its entry has to leave the other documents alone.
        then_undo=lambda: undone(shelf(SHOPPING, MITES, HIVES), ("replace_all", "veil", "hat"),
                                 ("replace_all", "varroa", "Varroa"))),
    # Length of a text whose first line is not empty.
    "length_first_line": cases(
        words=lambda: words("Bring the smoker and matches.", "Wear white."),
        only_line=lambda: words("Bees sleep at night."),
        minutes=lambda: [minutes("bee " * 100, "bee " * 80), minutes("bee " * 100, "bee " * 81)]),
}
