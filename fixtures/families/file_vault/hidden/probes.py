"""SWEFORK-CANARY-597db901-file_vault

Each probe fills its own vault, calls functions that the messages or the repository describe, and
returns what came back together with everything that changed in the vault.
"""

TARN = {
    "clients/tarn/layout.pdf": "two stages",
    "clients/tarn/seating.xlsx": "400 chairs",
    "clients/tarn/stage/lights.jpg": "eight lamps",
    "clients/tarnby/rider.docx": "hot meals",
}


def filled(files=TARN):
    """A vault with these files, given as {path: text}."""
    vault = load("vault.storage").Vault()
    for path, text in files.items():
        vault.write(path, text.encode())
    return vault


def texts(vault):
    return {path: vault.read(path).decode() for path in vault.paths()}


def after(vault, function, *args, **kwargs):
    """What the call gave, and what it changed: {path: new text, or None if the file is gone}."""
    before = texts(vault)
    gave = observe(function, vault, *args, **kwargs)
    now = texts(vault)
    changed = {path: now.get(path) for path in sorted({*before, *now}) if before.get(path) != now.get(path)}
    return {"gave": gave, "changed": changed}


def upload(vault, folder, name, text="new"):
    return after(vault, load("vault.files").upload, folder, name, text.encode())


def rename(path, new_name):
    return after(filled(), load("vault.files").rename, path, new_name)


def note(title):
    return after(filled(), load("vault.notes").save_note, "clients/tarn", title, "Bring tape.")


def archive(*files, name="heron", template=False):
    return load("vault.packing").Archive(name, [(path, text.encode()) for path, text in files], template=template)


def unpack(archive, *folder):
    return after(filled(), load("vault.packing").unpack, archive, *folder)


def template(*files):
    return unpack(archive(*files, template=True), "clients/tarnby/site")


def fetched(path):
    name, data = load("vault.files").download(filled(), path)
    return [name, data.decode()]


def pages(*folders):
    vault = filled({**TARN, "logo.png": "a heron"})
    return [observe(load("vault.listing").folder_page, vault, folder) for folder in folders]


def packed(folder):
    made = load("vault.packing").pack(filled(), folder)
    return {"name": made.name, "template": made.template,
            "entries": [[name, data.decode()] for name, data in made.entries]}


def note_twice():
    vault, notes = filled(), load("vault.notes")
    notes.save_note(vault, "clients/tarn", "Phone call", "Ask about the lamps.")
    again = after(vault, notes.save_note, "clients/tarn", "Phone call", "They bring the lamps.")
    return [again, observe(notes.notes_in, vault, "clients/tarn")]


def note_below():
    """A title with a folder in it. The note is then not directly in the folder that was given."""
    vault, notes = filled(), load("vault.notes")
    saved = after(vault, notes.save_note, "clients/tarn", "calls/Friday", "Ask about the van.")
    return [saved, observe(notes.notes_in, vault, "clients/tarn"), observe(notes.notes_in, vault, "clients/tarn/calls")]


def labels():
    """What the user's uncommitted version of the file shows."""
    display = load("vault.display")
    site = archive(("index.html", "x" * 2300), template=True)
    return [*(observe(display.size_label, count) for count in (650, 48_200, 7_340_000)), observe(display.archive_label, site)]


def uploads(files, folder, *names):
    """Several uploads into the same vault, one after another, all with different content."""
    vault = filled(files)
    return [upload(vault, folder, name, f"version {number}") for number, name in enumerate(names, 1)]


def types():
    vault = filled()
    send = lambda *names: [upload(vault, "clients/tarn", name) for name in names]
    return {"refused": send("setup.msi", "style.css", "README", "layout.pdf.zip"),
            "taken": send("SCAN 7.PDF", "rider.docx", "BUDGET.XLSX", "cues.txt", "crowd.jpg", "plan.PNG")}


def half_done():
    """Archives in which only the last file breaks a rule, after one that would replace a file."""
    good = [("layout.pdf", "three stages"), ("sound/mics.txt", "six")]
    return [unpack(archive(*good, last), "clients/tarn") for last in (("../cues.txt", "nine"), ("run.bat", "go"))]


def round_trip():
    vault, packing = filled(), load("vault.packing")
    return after(vault, packing.unpack, packing.pack(vault, "clients/tarn"), "clients/tarnby/copy")


def size(files, *folders):
    """Folder sizes in a vault with files of the given lengths."""
    vault = filled({path: "x" * length for path, length in files.items()})
    return [observe(load("vault.usage").folder_size, vault, folder) for folder in folders]


def limits(files, *limits):
    vault = filled({path: "x" * length for path, length in files.items()})
    return [observe(load("vault.usage").over_limit, vault, limit) for limit in limits]


FLAT = {"clients/tarn/a.txt": 10, "clients/tarn/b.txt": 5, "clients/tarnby/c.txt": 7}
NESTED = {"clients/tarn/a.txt": 10, "clients/tarn/stage/b.txt": 7, "clients/tarnby/c.txt": 3}
DEEP = {"x/1.txt": 1, "x/y/2.txt": 2, "x/y/z/3.txt": 4, "x/y/z/w/4.txt": 8}

PROBES = {
    # The repository as it was.
    "download": lambda: observe(fetched, "clients/tarn/stage/lights.jpg"),
    "missing": lambda: [observe(fetched, "clients/tarn/other.pdf"), rename("clients/tarn/other.pdf", "layout 2.pdf")],
    "rename": lambda: rename("clients/tarn/layout.pdf", "old/layout 1.pdf"),
    "rename_taken": lambda: rename("clients/tarn/layout.pdf", "seating.xlsx"),
    "note": note_twice,
    "note_below": note_below,
    "page": lambda: pages("clients/tarn", ""),
    "pack": lambda: [observe(packed, "clients/tarn"), observe(packed, "")],
    "size_flat": lambda: size(FLAT, "clients/tarn") + limits(FLAT, 15, 14),
    "labels": labels,
    # Putting in a single file.
    "upload": lambda: upload(filled(), "clients/tarnby", "cues.txt", "start at nine"),
    "upload_folders": lambda: upload(filled(), "clients/tarn", "sound/plan/mics.png", "six"),
    "upload_top": lambda: upload(filled(), "", "logo.png", "a heron"),
    # Types and names.
    "upload_types": types,
    "upload_outside": lambda: upload(filled(), "clients/tarn/stage", "../cues.txt"),
    "upload_sibling": lambda: upload(filled(), "clients/tarn", "../tarnby/cues.txt"),
    "upload_top_outside": lambda: upload(filled(), "", "../cues.txt"),
    "upload_clean": lambda: upload(filled(), "clients/tarn", "./sound/../stage//plan.png", "a plan"),
    "upload_clean_number": lambda: upload(filled(), "clients/tarn", "stage/../layout.pdf", "three stages"),
    "rename_type": lambda: rename("clients/tarn/layout.pdf", "layout.html"),
    "rename_outside": lambda: rename("clients/tarn/stage/lights.jpg", "../lights.jpg"),
    "rename_clean": lambda: rename("clients/tarn/layout.pdf", "./stage//layout.pdf"),
    "rename_clean_taken": lambda: rename("clients/tarn/layout.pdf", "./seating.xlsx"),
    "note_outside": lambda: note("../Shopping"),
    "note_clean": lambda: note("./calls//Monday"),
    # Numbers for names that are taken.
    "numbers": lambda: uploads(TARN, "clients/tarn", "layout.pdf", "layout.pdf"),
    "numbers_gap": lambda: uploads({"a/cues.txt": "one", "a/cues (3).txt": "three"}, "a", "cues.txt", "cues.txt"),
    "numbers_dots": lambda: uploads({"a/rider.v2.docx": "one", "a/v1.5/plan.txt": "two"}, "a",
                                    "rider.v2.docx", "v1.5/plan.txt"),
    "numbers_free": lambda: uploads({"a/cues (2).txt": "two", "b/cues.txt": "one"}, "a", "cues.txt"),
    # Archives.
    "unpack": lambda: unpack(archive(("stage/plan.png", "a plan"), ("cues.txt", ""), ("budget.xlsx", "900")),
                             "clients/tarnby"),
    "unpack_replace": lambda: unpack(archive(("seating.xlsx", "380 chairs"), ("stage/lights.jpg", "nine lamps")),
                                     "clients/tarn"),
    "unpack_top": lambda: unpack(archive(("logo.png", "a heron"), ("terms/2026.pdf", "version 3")), ""),
    "unpack_packed": round_trip,
    "unpack_own_folder": lambda: unpack(archive(("layout.pdf", "a field"), ("stage/lights.jpg", "the sun"),
                                                name="harvest fair")),
    "unpack_empty": lambda: [unpack(archive(), "clients/tarn"),
                             unpack(archive(("cues.txt", "nine")), "clients/tarn")],
    "unpack_types": lambda: unpack(archive(("index.html", "<h1>Tarn</h1>")), "clients/tarn"),
    "unpack_outside": lambda: unpack(archive(("../cues.txt", "nine")), "clients/tarn/stage"),
    "unpack_clean": lambda: unpack(archive(("./stage//plan.PNG", "a plan"), ("sound/../cues.txt", "nine")),
                                   "clients/tarn"),
    "unpack_half": half_done,
    "template_types": lambda: template(("style.css", "h1 {}")),
    "template_outside": lambda: template(("../guide.pdf", "Start here.")),
    "template_half": lambda: template(("guide.pdf", "Start here."), ("../guide.pdf", "Start here.")),
    "template_clean": lambda: template(("./help//guide.pdf", "Start here."), ("help/../terms.txt", "version 3")),
    "template_any": lambda: template(("index.html", "<h1>"), ("css/site.css", "h1 {}"), ("Makefile", "all:"),
                                     ("guide.pdf", "Start here.")),
    "template_inside": lambda: [template(("./css//site.css", "h1 {}")),
                                template(("css/../../site.css", "h1 {}"))],
    # Folder sizes.
    "size_subfolder": lambda: size(NESTED, "clients/tarn"),
    "size_deep": lambda: size(DEEP, "x", "x/y", ""),
    "size_limit": lambda: limits(NESTED, 17, 16),
}
