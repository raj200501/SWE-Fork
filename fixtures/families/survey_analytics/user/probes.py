"""What the user does to try the result out. Uses the sample data the user can see."""


def spring(**reader):
    visit = load("pollbook.session")
    survey = load("pollbook.loader").load_survey(WORKSPACE + "/data/spring.json")
    return visit.Session(survey, visit.Reader("Mira", **reader))


def averages(question):
    return observe(load("pollbook.averages").averages, spring(), question)


def table(**reader):
    return observe(load("pollbook.crosstab").cross_table, spring(**reader), "commute")


def week():
    """Thirteen more sheets, and what the list then says about them."""
    session, Sheet = spring(), load("pollbook.models").Sheet
    session.survey.sheets.extend(Sheet("Sales", {"wish": text}) for text in ["4 day week"] * 7 + ["5 day week"] * 6)
    report = observe(load("pollbook.freetext").common_answers, session, "wish")
    return {"value": [row for row in report["value"] if "day week" in row[0]]} if "value" in report else report


PROBES = {
    "mood": lambda: averages("mood"),
    "mood_and_tools": lambda: averages(["mood", "tools"]),
    "commute": table,
    "commute_steward": lambda: table(role="steward", trained=True),
    "week": week,
}
