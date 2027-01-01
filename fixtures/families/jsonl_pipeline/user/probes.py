"""What the user does to try the result out. Uses the sample data the user can see."""
import json


def read(name):
    with open(f"{WORKSPACE}/data/{name}", encoding="utf-8") as file:
        return file.read()


def load_lines(text, **options):
    schema = load("ingestkit.schema").read_schema(json.loads(read("trees.schema.json")))
    return load("ingestkit.loader").load_jsonl(text, schema, **options)


def trees():
    return load_lines(read("trees.jsonl"))


def as_shown(tree):
    """A height of 9 and one of 9.0 look the same to the user."""
    height = tree["height"]
    return tree | {"height": float(height) if isinstance(height, int) else height}


def first_look():
    """One tree that has everything, one with gaps, and the line that is cut off."""
    table = trees()
    return {"trees": [as_shown(table.find(key)) for key in (102, 107)],
            "line 4": [note.reason for note in table.rejected if note.line == 4]}


def whole_file():
    """Load everything and ask for the report. An error is part of what the user sees."""
    table = trees()
    report = observe(load("ingestkit.report").report_text, table)
    return {"report": report.get("value", report.get("raised")).splitlines()[0],
            "text instead of a height": [tree["id"] for tree in table.records if isinstance(tree["height"], str)]}


def three_in_batches_of_two():
    lines = read("trees.jsonl").splitlines()
    batches = []
    load_lines("\n".join(lines[:2] + lines[-1:]), batch_size=2,
               send=lambda batch: batches.append([tree["id"] for tree in batch]))
    return batches


def spreadsheet(*rows):
    """Add rows from a spreadsheet to the trees. It has all our columns: nobody said what it means if one is missing."""
    table = trees()
    text = "Species,Tree,Height in m,Dead branches,Remark\n" + "".join(row + "\n" for row in rows)
    return table, load("ingestkit.csv_import").import_csv(table, text)


def two_rows():
    table, result = spreadsheet("Turkish hazel,201,7.5,2,", "Field maple,202,5.2,,Next to the school")
    return {"added": result["added"],
            "species": [tree["species"] for tree in table.records if str(tree["id"]) in ("201", "202")]}


def row_to_repair():
    return spreadsheet("Turkish hazel,203,rather tall,1,")[1]["to_repair"]


def dead_branches():
    lines = load("ingestkit.report").report_text(trees()).splitlines()
    return [line for line in lines if line.startswith("Dead branches")]


PROBES = {"first_look": first_look, "whole_file": whole_file, "three_in_batches_of_two": three_in_batches_of_two,
          "two_rows": two_rows, "row_to_repair": row_to_repair, "dead_branches": dead_branches}
