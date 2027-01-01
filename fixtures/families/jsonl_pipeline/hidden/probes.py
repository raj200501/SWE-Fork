"""SWEFORK-CANARY-e2f47521-jsonl_pipeline

Each probe builds its own tables, uses only documented functions and returns what it saw.
"""
import json

PHONE = "555-0142"  # Typed into the wrong field. Once the record is rejected, it must not turn up anywhere.


def table_of(title, fields, records, contact):
    kit = load("ingestkit.schema")
    table = load("ingestkit.table").Table(kit.Schema(title, tuple(kit.Field(*field) for field in fields), contact))
    names = [field[0] for field in fields]
    table.records.extend(dict(zip(names, values, strict=True)) for values in records)
    return table


def hives(*records, contact="rosa@example.com"):
    """Has a contact unless a probe says otherwise, so that an exception for CSV files would show up elsewhere."""
    return table_of("Hives", (("hive", "int", "Hive no."), ("keeper", "text", "Keeper"),
                              ("change", "float", "Change (kg)"), ("frames", "int", "Frames", False),
                              ("note", "text", "Note", False)), records, contact)


def badges(*records):
    """Only texts, so that nothing here depends on how numbers are treated."""
    return table_of("Badges", (("code", "text", "Badge"), ("owner", "text", "Owner"),
                               ("room", "text", "Room", False)), records, None)


def look(table, **given):
    """Records, rejections by line, and where the phone number is. In a float field, 3 and 3.0 are the same."""
    floats = {field.name for field in table.schema.fields if field.type == "float"}

    def tidy(found):
        if isinstance(found, list):
            return [tidy(item) for item in found]
        return {name: float(value) if name in floats and type(value) is int else value
                for name, value in found.items()}

    places = dict(given)
    for name in dir(table):
        if not name.startswith("__") and not callable(getattr(table, name)):
            places[name] = getattr(table, name)
    notes = sorted(([note.line, note.reason] for note in table.rejected), key=lambda note: (note[0] or 0, note[1]))
    seen = {"records": tidy(list(table.records)), "rejected": notes,
            "kept": sorted(name for name, part in places.items() if PHONE in json.dumps(plain(part)))}
    return seen | ({"sent": tidy(given["sent"])} if "sent" in given else {})


def by_key(seen):
    """For probes in which the order of the records does not matter."""
    return seen | {"records": sorted(seen["records"], key=lambda record: str(next(iter(record.values()))))}


def text_of(lines):
    return "\n".join(line if isinstance(line, str) else json.dumps(line) for line in lines)


def jsonl(*lines):
    return look(load("ingestkit.loader").load_jsonl(text_of(lines), hives().schema))


def sending(*lines, **options):
    """Load with a receiver that copies each batch the moment it arrives."""
    sent = []
    table = load("ingestkit.loader").load_jsonl(text_of(lines), hives().schema,
                                                send=lambda batch: sent.append(plain(list(batch))), **options)
    return look(table, sent=sent)


def batch_keys(count, **options):
    lines = [{"hive": 700 + n, "keeper": "Jo", "change": 0.5, "frames": 6, "note": None} for n in range(1, count + 1)]
    seen = sending(*lines, **options)
    return {"sent": [[record["hive"] for record in batch] for batch in seen["sent"]], "records": seen["records"]}


def typed_in(table, *entries):
    for values in entries:
        load("ingestkit.manual").add_record(table, values)
    return look(table)


def corrected(table, *lines):
    changed = load("ingestkit.corrections").apply_corrections(table, text_of(lines))
    return look(table) | {"changed": changed}


def imported(table, text, *numbers, rows=False):
    """Import a CSV file. ``numbers`` are the counters to report, ``rows`` adds the ones to repair."""
    result = load("ingestkit.csv_import").import_csv(table, text)
    seen = look(table, result=result) | {name: result[name] for name in numbers}
    return seen | ({"to_repair": result["to_repair"]} if rows else {})


def stats(table, name):
    found = load("ingestkit.stats").column_stats(table, name)
    numbers = (found.lowest, found.highest, found.mean, found.median)
    return [found.count, found.missing, *(None if number is None else float(number) for number in numbers)]


def frames(*values):
    return hives(*((20 + n, "Milo", 1.5, value, None) for n, value in enumerate(values)))


def monthly():
    table = hives((21, "Edda", 2.5, 8, None), (22, "Milo", -1.0, None, None), (23, "Jo", 6.0, 10, "Near the road"),
                  (24, "Jo", 0.5, 3, None))
    table.rejected.append(load("ingestkit.table").Rejection(3, "not a JSON object"))
    return table


def schema():
    found = load("ingestkit.schema").read_schema({"title": "Wells", "contact": "omar@example.org", "fields": [
        {"name": "well", "type": "int", "label": "Well no."}, {"name": "depth", "type": "float", "required": False},
        {"name": "owner", "type": "text", "label": "Owner", "required": False}]})
    return {"title": found.title, "contact": found.contact, "key": found.key,
            "fields": [[field.name, field.type, field.label, field.required] for field in found.fields]}


TITLES = "Hive no.,Keeper,Change (kg),Frames,Note\n"
# The columns are not in the order of the schema, and line 6 has two mistakes.
GAPS = (f"Change (kg),Hive no.,Note,Keeper,Frames\n1.5,83,,Edda,8\ncall {PHONE},84,,Milo,9\n0.5,85,At the fence,,9\n"
        "2.25,86,,Jo,9.5\na lot,88,,,7\n-0.75,87,,Jo,\n")
REPAIR = (f"Hive no.,Colour,Keeper,Change (kg),Frames,Note\n94,green,Edda,1.5,8,\n95,blue, Milo ,call {PHONE},09,\n"
          '96,red,,2.5,7,"By the gate, left"\n')

PROBES = {
    # The repository as it was.
    "schema": schema,
    "manual": lambda: typed_in(hives(), {"hive": 21, "keeper": "Edda", "change": 1.5, "frames": 9, "colour": "red"},
                               {"hive": 21, "keeper": "Milo", "change": 0.5, "frames": 7}),
    "corrections": lambda: corrected(
        hives((22, "Edda", 1.5, 9, None), (23, "Milo", 0.5, None, None)),
        {"hive": 23, "change": 2.25, "colour": "green", "note": "Moved"}, {"hive": 24, "change": 1.75},
        "hive 22: 3 kg"),
    "stats": lambda: [stats(monthly(), "change"), stats(monthly(), "frames"), stats(frames(None, None), "frames")],
    "report": lambda: load("ingestkit.report").report_text(monthly()),
    "bar": lambda: [load("ingestkit.layout").bar(*numbers) for numbers in ((6, 24), (3, 0))],
    # JSON lines.
    "jsonl": lambda: jsonl({"hive": 31, "keeper": "Edda", "colour": "blue", "change": 1.5, "frames": 9, "note": "Loud"},
                           "", {"hive": 32, "keeper": "Milo", "change": -0.5}),
    "jsonl_unreadable": lambda: jsonl({"hive": 33, "keeper": "Jo", "change": 2.5}, '{"hive": 34, "keep', "[35]",
                                      {"hive": 36, "keeper": "Jo", "change": 3.5}),
    # Batches.
    "batches": lambda: batch_keys(7, batch_size=3),
    "batches_exact": lambda: [batch_keys(count, batch_size=size) for count, size in ((6, 3), (2, 1), (0, 3))],
    "batches_default": lambda: [len(batch) for batch in batch_keys(201)["sent"]],
    "batches_size": lambda: [observe(batch_keys, 2, batch_size=size) for size in (0, -1)],
    # Only records that fit.
    "loader_numbers": lambda: jsonl({"hive": "37", "keeper": "Edda", "change": "-1.25", "frames": "9", "note": "2026"},
                                    {"hive": 38, "keeper": "Milo", "change": 0, "frames": None},
                                    {"hive": 39, "keeper": "66", "change": 3, "frames": 0}),
    "loader_rejected": lambda: jsonl({"hive": 41, "keeper": "Edda", "change": f"call {PHONE}"},
                                     {"hive": 42, "keeper": "Milo", "change": 0.5},
                                     {"frames": "many", "change": 1.25, "hive": 43},
                                     {"hive": 44, "keeper": 7},
                                     {"hive": 45, "keeper": "Jo", "change": None},
                                     {"hive": 46, "keeper": "Jo", "change": 1.25, "frames": "9.5"},
                                     {"hive": "47", "keeper": "Jo", "change": "0.75", "frames": "8"}),
    "loader_batches": lambda: sending({"hive": 71, "keeper": "Edda", "change": "1.5"},
                                      {"hive": 72, "keeper": "Edda", "change": PHONE},
                                      {"hive": "73", "keeper": "Milo", "change": 0.25},
                                      {"hive": 74, "change": 0.25},
                                      {"hive": 75, "keeper": "Jo", "change": 2.5, "frames": "4"}, batch_size=2),
    "manual_numbers": lambda: typed_in(hives((51, "Edda", 1.5, 9, None)),
                                       {"hive": "52", "keeper": "Ada", "change": "-0.5", "frames": "10"},
                                       {"hive": 53, "keeper": "Ada", "change": "4"}),
    "manual_rejected": lambda: typed_in(hives((51, "Edda", 1.5, 9, None)),
                                        {"hive": 54, "keeper": "Ada", "change": PHONE},
                                        {"hive": 55, "change": 1.75, "note": "New"},
                                        {"hive": 56, "keeper": "Ada", "change": 2.25, "frames": 7.5}),
    "manual_key": lambda: typed_in(hives((51, "Edda", 1.5, 9, None)),
                                   {"hive": "51", "keeper": "Milo", "change": "2.5"}),
    "corrections_numbers": lambda: corrected(hives((61, "Edda", 1.5, 8, None), (62, "Milo", 0.25, None, None)),
                                             {"hive": 62, "change": "-2.5", "frames": "7"}),
    "corrections_rejected": lambda: corrected(hives((61, "Edda", 1.5, 8, None), (62, "Milo", 0.25, None, None)),
                                              {"hive": 61, "frames": 6, "change": PHONE},
                                              {"hive": 62, "note": "South side"}, {"hive": 62, "keeper": None}),
    # CSV files.
    "csv": lambda: imported(badges(("A7", "Lea", "Attic")), 'Room,Owner,Building,Badge\n,"Haddad, Omar",West,B2\n'
                                                            "Cellar,Priya,East,C5\n", "added"),
    "csv_titles_only": lambda: imported(badges(("A7", "Lea", "Attic")), "Badge,Owner,Room\n", "added"),
    "csv_replace": lambda: by_key(imported(
        badges(("A7", "Lea", "Attic"), ("B2", "Omar", "Cellar"), ("C5", "Priya", None)),
        "Badge,Owner,Room\nB2,Omar,\nD9,Sam,\nA7,Noor,Studio\n", "added", "replaced")),
    "csv_replace_none": lambda: imported(badges(("A7", "Lea", "Attic")), "Badge,Owner,Room\nD9,Sam,\n",
                                         "added", "replaced"),
    "csv_spaces": lambda: imported(badges(), "Badge,Owner,Room\n E4 , Yuki Mori,  Loft \n"),
    "csv_numbers": lambda: imported(hives(contact=None), "Keeper,Hive no.,Change (kg),Frames,Note\n"
                                                         "Edda,81,-1.25,9,2026\nMilo,82,0,,\n", "added"),
    "csv_rejected": lambda: imported(hives(contact=None), GAPS, "added"),
    "csv_contact": lambda: imported(hives(), GAPS, "added"),
    "csv_replace_key": lambda: by_key(imported(
        hives((91, "Edda", 1.5, 8, None), (92, "Milo", 0.25, 7, None), contact=None),
        TITLES + f"91,Ada,2.5,10,\n92,Milo,{PHONE},6,\n93,Jo,1.0,,\n", "added", "replaced")),
    "csv_repair": lambda: imported(hives(), REPAIR, "added", rows=True),
    "csv_nothing_to_repair": lambda: imported(hives(), TITLES + "98,Jo,0.75,,\n", "added", rows=True),
    "csv_repair_replace": lambda: by_key(imported(
        hives((97, "Edda", 1.5, 8, None)), TITLES + "97,Edda,a bit,5,\n98,Jo,0.75,,\n",
        "added", "replaced", rows=True)),
    # Zeros.
    "zeros": lambda: stats(frames(0, 4, None, 0, 12), "frames"),
    "zeros_report": lambda: load("ingestkit.report").report_text(
        hives((25, "Edda", 0.0, 0, None), (26, "Milo", 1.5, None, None), (27, "Jo", 0, 0, None),
              (28, "Jo", 0.9, None, None))).splitlines()[2:4],
}
