"""What the user does to try the result out. Uses the sample data the user can see."""


def sample():
    return load("vault.storage").load_vault(WORKSPACE + "/data/sample.json")


def page(vault, folder):
    return observe(load("vault.listing").folder_page, vault, folder)


def put(name, text):
    """Upload into the Kestrel folder, then open the page of that folder."""
    vault = sample()
    report = observe(load("vault.files").upload, vault, "clients/kestrel", name, text.encode())
    return page(vault, "clients/kestrel") if "value" in report else report


def put_program():
    """The same with a file that we do not want. However it is refused, the page shows the result."""
    vault = sample()
    observe(load("vault.files").upload, vault, "clients/kestrel", "setup.exe", b"MZ")
    return page(vault, "clients/kestrel")


def hand_over(folder, files, **marks):
    """Unpack an archive, then open the page of the folder."""
    vault, packing = sample(), load("vault.packing")
    archive = packing.Archive("kestrel-june", [(name, text.encode()) for name, text in files], **marks)
    report = observe(packing.unpack, vault, archive, folder)
    return page(vault, folder) if "value" in report else report


PROBES = {
    "sketch": lambda: put("sketch.pdf", "Two long tables."),
    "program": put_program,
    "second_menu": lambda: put("menu.docx", "Menu for the winter."),
    "archive": lambda: hand_over("clients/kestrel", [("plan.pdf", "The terrace."), ("photos/garden.jpg", "(photo)")]),
    "template": lambda: hand_over("clients/kestrel/site", [("index.html", "<h1>Kestrel</h1>")], template=True),
    "size": lambda: observe(load("vault.usage").folder_size, sample(), "clients/rowan"),
}
