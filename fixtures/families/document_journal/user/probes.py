"""What the user does to try the result out. Uses the sample data the user can see."""


def lake():
    return load("draftroom.project").load_project(WORKSPACE + "/data/lake.txt")


def insert():
    project = lake()
    load("draftroom.editing").insert_lines(project, "packing", 3, ["A torch for the way back."])
    return project.document("packing").lines


def rename_and_undo():
    project = lake()
    load("draftroom.editing").edit_line(project, "bus", 2, "Bus 14 leaves every hour, but not at noon.")
    load("draftroom.renaming").rename(project, "packing", "Packing list")
    load("draftroom.undo").undo(project)
    return [project.document("packing").title, project.document("ridge").lines[3], project.document("bus").lines[1]]


def paste():
    project = lake()
    load("draftroom.editing").edit_line(project, "bus", 2, "Bus 14 leaves every hour.\nAt noon there is none.")
    return project.document("bus").lines


def replace():
    project = lake()
    numbers = load("draftroom.replace").replace_all(project, "14", "27")
    return [numbers, project.document("ridge").lines[1], project.document("bus").lines[1]]


def replace_title():
    project = lake()
    load("draftroom.replace").replace_all(project, "What to pack", "Packing list")
    return [project.document("packing").title, project.document("ridge").lines[3]]


def replace_case():
    project = lake()
    load("draftroom.replace").replace_all(project, "gps", "GPS")
    return project.case_changes


def count_words():
    project = lake()
    load("draftroom.editing").edit_line(project, "packing", 1, "Pack the evening before.")
    return load("draftroom.stats").word_count(project.document("packing"))


PROBES = {
    "insert": insert,
    "rename_and_undo": rename_and_undo,
    "paste": paste,
    "replace": replace,
    "replace_title": replace_title,
    "replace_case": replace_case,
    "count_words": count_words,
}
