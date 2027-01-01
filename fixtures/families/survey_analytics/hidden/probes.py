"""SWEFORK-CANARY-1c45d1b6-survey_analytics

Each probe hands in its own sheets, calls documented functions and returns what it saw.
"""
from itertools import zip_longest

QUESTIONS = (
    ("noise", "How do you cope with the noise?", "scale"),
    ("light", "Is there enough light?", "scale"),
    ("lunch", "What do you have for lunch?", "choice", ("soup", "salad", "sandwich", "nothing")),
    ("shift", "Which shift do you prefer?", "choice", ("early", "late")),
    ("idea", "What would help you most?", "text"),
)
OPTIONS = {question[0]: question[3] for question in QUESTIONS if question[2] == "choice"}


def picks(**people):
    """An answer for each person, such as soup=5. Those who are ``skipped`` gave none."""
    return [None if answer == "skipped" else answer for answer, number in people.items() for _ in range(number)]


def sheets(department, **answers):
    """One sheet per person. Each argument lists the answers of the whole department to one question."""
    Sheet = load("pollbook.models").Sheet
    return [Sheet(department, {question: answer for question, answer in zip(answers, person) if answer is not None})
            for person in zip(*answers.values(), strict=True)]


def session(*departments, role="staff", trained=False):
    """A survey in which the sheets of all departments come in turn, and the person who looks at it."""
    models, visit = load("pollbook.models"), load("pollbook.session")
    mixed = [sheet for row in zip_longest(*departments) for sheet in row if sheet is not None]
    survey = models.Survey("Autumn survey", [models.Question(*question) for question in QUESTIONS], mixed)
    return visit.Session(survey, visit.Reader("Ilse Brandt", role, trained))


STEWARD = {"role": "steward", "trained": True}


def turnout(visit):
    return observe(load("pollbook.turnout").turnout, visit)


def tally(visit, question="lunch"):
    return observe(lambda: [(bar.option, bar.people, bar.percent)
                            for bar in load("pollbook.tally").tally(visit, question)])


def answers(visit, **options):
    return observe(load("pollbook.freetext").common_answers, visit, "idea", **options)


def averages(visit, question="noise"):
    return observe(load("pollbook.averages").averages, visit, question)


def whole_table(visit, question="lunch"):
    return observe(load("pollbook.crosstab").cross_table, visit, question)


def table(visit, question="lunch"):
    """The rows of the departments and the columns of the options. The table may have others as well."""
    report = whole_table(visit, question)
    if "value" not in report:
        return report
    departments, options = {sheet.department for sheet in visit.survey.sheets}, OPTIONS.get(question, ())
    return {"value": {department: {option: cell for option, cell in row.items() if option in options}
                      for department, row in report["value"].items() if department in departments}}


def small_numbers(visit):
    """Each number below five, in whatever row and column of the table it is."""
    report = whole_table(visit)
    if "value" not in report:
        return report
    return {"value": [[department, option, cell] for department, row in report["value"].items()
                      for option, cell in row.items() if isinstance(cell, (int, float)) and cell < 5]}


def company(visit, *options):
    """These cells of the row for the whole company."""
    report = whole_table(visit)
    if "value" not in report:
        return report
    return {"value": {option: report["value"]["All"][option] for option in options}}


# Surveys ------------------------------------------------------------------------------------

def busy(**reader):
    """Every number about this survey is about five or more people, except for some zeros in lunches by department."""
    return session(
        sheets("Workshop", lunch=picks(sandwich=5, nothing=8, skipped=1), shift=picks(early=8, late=5, skipped=1),
               idea=["Sit-stand desks", "sit stand desks!", "  SIT-STAND   desks",
                     *["Longer breaks"] * 3, *[None] * 8]),
        sheets("Kitchen", lunch=picks(soup=6, salad=6), shift=picks(early=5, late=7),
               idea=[*["sit stand desks"] * 3, *["longer breaks."] * 2, *[None] * 7]), **reader)


def mixed(**reader):
    """Twelve, five and four people. The small numbers are a 4, a 1 and a 0, and 20 and 0 percent."""
    return session(
        sheets("Workshop", noise=[3, 4, 2, 5, 3, 3, 4, 2, 5, 4, 3, 1], lunch=picks(soup=2, salad=3, nothing=7),
               shift=picks(early=8, late=4),
               idea=["Fresh air", "fresh air", "Plants", "Plants", "FRESH AIR!", "Fresh air", *[None] * 6]),
        sheets("Kitchen", noise=[4, 3, 5, 2, 4], lunch=picks(soup=2, salad=1, nothing=2), shift=picks(early=3, late=2),
               idea=["fresh  air", "Fresh air", "plants.", "Plants", None]),
        sheets("Archive", noise=[1, 2, 1, 2], lunch=picks(soup=1, nothing=2, skipped=1),
               shift=picks(early=2, late=1, skipped=1), idea=["A nap room", None, None, None]),
        **reader)


def lunches(**reader):
    """The small numbers are a 4, a 3, a 2 and a 1. None is a 0, and none is about the whole company."""
    return session(sheets("Workshop", lunch=picks(soup=5, salad=4, sandwich=2, nothing=8, skipped=6)),
                   sheets("Archive", lunch=picks(soup=3, salad=6, sandwich=7, nothing=1, skipped=2)), **reader)


def shared_lunches(**reader):
    """Soup is a small number in both departments, but not in the whole company."""
    return session(sheets("Workshop", lunch=picks(soup=4, salad=2, sandwich=1, nothing=7)),
                   sheets("Archive", lunch=picks(soup=3, salad=2, sandwich=2, nothing=5)), **reader)


def two_departments():
    return session(sheets("Workshop", noise=[3, 2, 4, 3, 3, 5, 4], light=[2, 2, 3, 1, 3, 4, 2]),
                   sheets("Kitchen", noise=[5, 4, 4, 5, 3, 5], light=[4, 4, 5, 5, 2, 3]))


def ideas(*texts):
    return session(sheets("Workshop", idea=list(texts)))


def scanned():
    survey = load("pollbook.loader").parse_survey({
        "title": "On paper", "questions": [
            {"id": "noise", "text": "How loud is it?", "kind": "scale"},
            {"id": "light", "text": "How bright is it?", "kind": "scale"},
            {"id": "lunch", "text": "What is for lunch?", "kind": "choice", "options": ["soup", "salad"]},
            {"id": "idea", "text": "Any ideas?", "kind": "text"}],
        "sheets": [{"department": "Kitchen", "answers": {"noise": " 4", "light": "  ", "lunch": "soup ", "idea": ""}},
                   {"department": "Archive", "answers": {"noise": 2, "light": None, "idea": "  2 more windows "}}]})
    return [sheet.answers for sheet in survey.sheets]


PROBES = {
    # The repository as it was.
    "turnout": lambda: turnout(busy()),
    "tally": lambda: tally(busy()),
    "answers": lambda: [answers(busy()), answers(busy(), limit=1)],
    "overview": lambda: observe(load("pollbook.overview").overview, busy()),
    "scanned": lambda: observe(scanned),
    "tally_of_a_scale": lambda: tally(busy(), "noise"),
    "last_call": lambda: observe(load("pollbook.invites").last_call, busy().survey, "Selma"),
    # Averages.
    "averages": lambda: averages(two_departments()),
    "averages_skipped": lambda: averages(session(
        sheets("Workshop", noise=[3, None, 2, None, 4, None, 3, 5]), sheets("Kitchen", noise=[1, 2, 2, 1, 2]))),
    "averages_wrong_question": lambda: [averages(busy(), question) for question in ("lunch", "nose")],
    "together": lambda: averages(two_departments(), ["noise", "light"]),
    "together_skipped": lambda: averages(session(
        sheets("Workshop", noise=[5, 4, 4, 3, 5, 2], light=[None, 1, None, 2, None, None])), ["noise", "light"]),
    "list_of_one": lambda: averages(two_departments(), ["light"]),
    "together_wrong_question": lambda: averages(two_departments(), ["noise", "lunch"]),
    # Few people.
    "few_averages": lambda: averages(mixed()),
    "few_averages_skipped": lambda: averages(session(
        sheets("Workshop", noise=[2, 3, None, None, 2, None, 4]),
        sheets("Kitchen", noise=[2, None, 3, 3, None, 4, 4]))),
    "few_averages_nobody": lambda: averages(session(
        sheets("Garage", noise=[None] * 6), sheets("Archive", noise=[2, 3, 1, 2]),
        sheets("Kitchen", noise=[4, 3, 5, 3, 4]))),
    "few_averages_together": lambda: averages(session(
        sheets("Workshop", noise=[4, 3, 5, 2, 4], light=[2, 2, 3, 1, 3]),
        sheets("Archive", noise=[1, 2], light=[2, 2])), ["noise", "light"]),
    "few_people_many_answers": lambda: averages(session(
        sheets("Workshop", noise=[3, 4, 3, 4, None, None], light=[None, None, None, None, 3, 4]),
        sheets("Garage", noise=[4, None, 3, 5, None, None], light=[5, 4, None, None, None, None]),
        sheets("Archive", noise=[2, 1, 2], light=[1, 1, 3])), ["noise", "light"]),
    "few_turnout": lambda: turnout(mixed()),
    "few_tally": lambda: tally(mixed()),
    "few_answers": lambda: answers(mixed()),
    "few_overview": lambda: observe(load("pollbook.overview").overview, mixed()),
    # The cross table.
    "table": lambda: table(busy(), "shift"),
    "table_options": lambda: {name: sorted(row) for name, row in table(busy())["value"].items()},
    "table_departments": lambda: sorted(table(session(
        sheets("Workshop", lunch=picks(soup=9, nothing=7)), sheets("Reception", lunch=picks(skipped=6))))["value"]),
    "table_wrong_question": lambda: [table(busy(), question) for question in ("noise", "launch")],
    "table_few": lambda: table(lunches()),
    "table_nobody": lambda: table(busy()),
    "table_small_numbers": lambda: small_numbers(lunches()),
    "table_few_other_readers": lambda: [table(lunches(role="steward")), table(lunches(role="lead", trained=True))],
    "table_steward": lambda: table(lunches(**STEWARD)),
    "table_nobody_steward": lambda: table(busy(**STEWARD)),
    "table_skipped": lambda: observe(lambda: whole_table(lunches())["value"]["Workshop"]["no answer"]),
    "company_many": lambda: company(shared_lunches(), "soup", "nothing"),
    "company_few": lambda: company(shared_lunches(), "salad", "sandwich"),
    "company_steward": lambda: company(shared_lunches(**STEWARD), "soup", "salad", "sandwich", "nothing"),
    "steward_elsewhere": lambda: {"averages": averages(mixed(**STEWARD)), "turnout": turnout(mixed(**STEWARD)),
                                  "tally": tally(mixed(**STEWARD)), "answers": answers(mixed(**STEWARD))},
    # Free text with digits.
    "two_numbers": lambda: answers(ideas(*["Open until 8", "Open until 9"] * 5, "Open until 8")),
    "only_numbers": lambda: answers(ideas(*["45", "30"] * 5, "45")),
    "numbers_in_other_spellings": lambda: answers(ideas(
        "20-minute breaks", "10 minute breaks", "20 minute breaks", "10-minute breaks", "20 Minute Breaks!",
        "10 Minute  breaks", "20  minute breaks", "10 minute breaks.", "20 MINUTE BREAKS", "10 minute BREAKS",
        "20 minute breaks")),
}
