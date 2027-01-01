"""SWEFORK-CANARY-700850a2-release_notes

The probes write down a few changes of their own, call the documented functions and return what came back.
Versions with two digits after the dot are only in the file and where the order of versions is the question.
"""
import re
from datetime import date


def change(number, text, component="Calendar", *, kind="change", visibility="public", author="Ines", advisory=None):
    return load("changelog.model").Entry(kind, visibility, f"WIK-{number}", component, author, text, advisory)


def security(number, text, advisory=None, online=None, component="Calendar", **more):
    """``advisory`` is its id, and ``online`` is the day on which its page goes online."""
    if advisory:
        advisory = load("changelog.model").Advisory(advisory, date.fromisoformat(online))
    return change(number, text, component, kind="security", advisory=advisory, **more)


def internal(number, text, component="Calendar", **more):
    return change(number, text, component, visibility="internal", **more)


def improvements(*numbers):
    return [change(number, f"Improvement {number}") for number in numbers]


def release(version, released, *entries):
    return load("changelog.model").Release(version, date.fromisoformat(released), list(entries))


def refused(call, *args):
    """If it raises BadEntry: the tickets that the message names. A subclass is as good as the error itself."""
    try:
        return {"value": plain(call(*args))}
    except load("changelog.model").BadEntry as error:
        return {"raised": "BadEntry", "tickets": sorted(set(re.findall(r"WIK-\d+", str(error))))}


# What exists from the start -----------------------------------------------------------------------------

def parse(text):
    """Every version and every column of a file, as the parser returns them."""
    def columns(entry):
        advisory = [entry.advisory.id, entry.advisory.online.isoformat()] if entry.advisory else None
        return [entry.kind, entry.visibility, entry.ticket, entry.component, entry.author, entry.text, advisory]
    return [[item.version, item.released.isoformat(), [columns(entry) for entry in item.entries]]
            for item in load("changelog.parser").parse_changes(text)]


FILE = """\
# A comment
== 2.30 2031-02-10 ==
feature | public | WIK-501 | Themes | Runa | Dark colours for the calendar
fix | internal | WIK-502 | Uploads | Pavel | Upload tests use smaller pictures

== 2.4 2030-06-18 ==
security | public | WIK-411 | Uploads | Ines | File names are checked | ADV-2030-09 | 2030-07-02
security | public | WIK-414 | Calendar | Pavel | Private events stay private
"""
FILE_WITH_TYPING_ERROR = """\
== 2.5 2030-08-01 ==
feature | public | WIK-420 | Themes | Runa | More colours
faeture | public | WIK-421 | Themes | Runa | Fewer colours
"""


def whats_new(releases, **options):
    """Version, day and changes of everything that the window shows."""
    shown = load("changelog.window").whats_new(releases, **options)
    return [[version["version"], version["released"], version["changes"]] for version in shown]


def forum_post(item):
    post = load("changelog.forum").forum_post(item)
    return {field: post[field] for field in ("title", "changes", "more")}


def version_page(item):
    return load("changelog.website").version_page(item)


def overview(releases, *columns):
    rows = load("changelog.overview").overview(releases)
    return [[getattr(row, column) for column in columns] for row in rows]


def overview_after_publishing(item):
    """What we publish has its own order, but the release has to keep its entries as they are.

    Early in the conversation some of these functions do not exist yet. That does not matter here.
    """
    for publish in (lambda: whats_new([item]), lambda: forum_post(item), lambda: version_page(item),
                    lambda: release_notes(item), lambda: newsletter_lines([item], "2031-12-01", "2032-02-01")):
        observe(publish)
    return overview([item], "tickets")


def every_state():
    """Security entries with an advisory, without one, and internal. None of them is at the top."""
    return [release("3.3", "2031-05-05", change(531, "Maps in pages", author="Runa"),
                    security(532, "Map tiles come from our own server", "ADV-2031-04", "2031-05-26", author="Pavel"),
                    internal(533, "Map tests are quicker")),
            release("3.4", "2031-06-16", change(541, "Maps can be printed"), security(542, "Map links expire"),
                    internal(543, "New password for the build server", kind="security"))]


def four_versions():
    """3.5.1 came out after 3.7, but 3.7 is the higher version. An advisory is missing in 3.4.

    The window shows three versions, so 3.4 is not in it.
    """
    return [release("3.5.1", "2031-09-08", change(551, "Lists can be folded again", kind="fix"),
                    change(552, "Lists can be copied again", kind="fix")),
            release("3.7", "2031-09-01", internal(571, "List tests are quicker")),
            release("3.4", "2031-06-16", change(541, "Maps can be printed"), security(542, "Map links expire")),
            release("3.6", "2031-08-04", change(561, "Lists can be sorted"), internal(562, "New server for the tests"),
                    change(563, "Lists can be shared"))]


def five_improvements():
    return release("3.8", "2031-09-15", *improvements(581, 582), internal(583, "New test data"),
                   *improvements(584, 585, 586))


def menus():
    """The internal security entry stays out, so it needs no advisory."""
    return release("3.9", "2031-09-22", change(591, "Menus open faster", kind="fix"), change(592, "Menus have icons"),
                   change(593, "Menus can be moved", kind="feature"),
                   internal(594, "New keys for the test server", kind="security"),
                   change(595, "Menus close again", kind="fix"), change(596, "Menus have a search", kind="feature"))


# Notes --------------------------------------------------------------------------------------------------

def release_notes(item):
    return load("changelog.notes").release_notes(item)


def notes(item):
    """The notes in pieces. Empty lines and the names of components are not reported."""
    def read():
        heading, *lines = [line for line in release_notes(item).splitlines() if line.strip()]
        components = {entry.component for entry in item.entries}
        return {"heading": heading, "changes": [line for line in lines if line.startswith("- ")],
                "other": [line for line in lines if not line.startswith("- ") and line not in components]}
    return observe(read)


def notes_by_component(item):
    """The changes below each component. ``top`` has those that come before the first component."""
    def read():
        components = {entry.component for entry in item.entries}
        groups, current = {"top": []}, "top"
        for line in release_notes(item).splitlines()[1:]:
            if line in components:
                current = line
                groups[current] = []
            elif line.startswith("- "):
                groups[current].append(line)
        return groups | {"top": sorted(groups["top"])}
    return observe(read)


def calendar():
    return release("4.0", "2031-09-03", change(611, "Weeks can start on a Sunday"),
                   internal(612, "Calendar tests are quicker"), change(613, "Long events no longer hide short ones"))


def nothing_to_show():
    return [release("4.3", "2031-10-20", internal(615, "Calendar tests run at night")), release("4.3", "2031-10-20")]


def three_components():
    """Neither the order of the entries nor the ticket numbers put the components into alphabetical order."""
    return release("4.1", "2031-09-29", change(671, "Pages fit on small paper", "Printing"),
                   change(675, "Comments can be sorted", "Comments"), change(674, "Uploads can be paused", "Uploads"),
                   change(672, "Comments have a link", "Comments"), internal(673, "More test files", "Uploads"),
                   change(670, "Large files no longer get stuck", "Uploads"))


def quiet_component():
    return release("4.2", "2031-10-06", internal(682, "Themes are built in parallel", "Themes"),
                   change(681, "Comments can be folded", "Comments"))


def past_a_thousand():
    return release("6.9", "2033-01-10", *improvements(1002, 998, 1010))


# Security entries in everything that exists after the second turn ---------------------------------------

def calendar_security():
    """The pages of both advisories go online some weeks after the version."""
    return release("4.4", "2031-10-27", change(621, "Events can have a colour"),
                   security(622, "Private events stay out of exports", "ADV-2031-11", "2031-11-17"),
                   change(623, "Reminders arrive on time again"),
                   security(624, "Invitations can no longer be guessed", "ADV-2031-12", "2031-11-24"))


def security_at_the_end():
    return release("4.4", "2031-10-27", *improvements(601, 602, 603), *calendar_security().entries)


def security_in_components():
    """In each component the security entry has the highest ticket number."""
    return release("4.6", "2031-12-15", change(661, "Pictures can be turned", "Uploads"),
                   change(665, "Comments can have pictures", "Comments"),
                   security(667, "Uploads are checked for scripts", "ADV-2031-13", "2032-01-12", "Uploads"),
                   change(663, "Comments show the time", "Comments"),
                   security(668, "Deleted comments are gone for good", "ADV-2031-14", "2032-01-19", "Comments"))


def security_and_other_kinds():
    return release("4.8", "2032-01-26", change(651, "Search finds numbers", kind="fix"),
                   security(652, "Search no longer shows private pages", "ADV-2032-01", "2032-02-16"),
                   change(653, "Search results have pictures"),
                   change(654, "Search can be limited to a month", kind="feature"),
                   security(655, "Search links are checked", "ADV-2032-02", "2032-02-23"))


def internal_security():
    return release("4.7", "2031-12-29", internal(641, "New keys for the build server", kind="security"),
                   change(642, "Events can be copied"))


def no_advisory():
    return release("4.5", "2031-11-10", *improvements(631, 632, 633), security(634, "Guests no longer see names"))


# Newsletter ---------------------------------------------------------------------------------------------

def newsletter_lines(releases, since, day, **options):
    days = date.fromisoformat(since), date.fromisoformat(day)
    return load("changelog.newsletter").newsletter_lines(releases, *days, **options)


def newsletter(*args, **options):
    """All lines except the one that says how many changes are missing. That one has its own probes.

    It is left out even if its wording is wrong. Lines about a change start with a version.
    """
    return observe(lambda: [line for line in newsletter_lines(*args, **options) if not line.startswith("and ")])


def tickets(*args, **options):
    """Only which changes are in it."""
    return observe(lambda: re.findall(r"WIK-\d+", "\n".join(newsletter_lines(*args, **options))))


def after_the_limit(*args, limit):
    """Everything that comes after the changes that fit."""
    return observe(lambda: newsletter_lines(*args, limit=limit)[limit:])


def spring():
    """The internal security entry stays out, so it needs no advisory."""
    return [release("5.1", "2032-03-01", change(711, "Calendars can be printed"),
                    internal(712, "New password for the printer", kind="security"),
                    change(713, "Holidays are marked again")),
            release("5.2", "2032-03-22", change(716, "Comments can be searched", "Comments"),
                    change(714, "Uploads show how long they take", "Uploads"))]


def every_other_day():
    """5.6 comes out after the newsletter. Its security entry has no advisory yet, but it is not in the list."""
    return [release("5.5", "2032-04-07", *improvements(725)), release("5.3", "2032-04-03", *improvements(723)),
            release("5.6", "2032-04-09", *improvements(726), security(727, "Old links no longer open private pages")),
            release("5.4", "2032-04-05", *improvements(724))]


def seven_changes():
    return [release("5.7", "2032-05-03", *improvements(741, 742, 743, 744)),
            release("5.8", "2032-05-10", *improvements(751, 752), internal(753, "Icon tests"), *improvements(754))]


def backport():
    return [release("6.5", "2032-09-06", change(801, "Pages with many tables open again"),
                    change(803, "Tables can have a title")),
            release("6.6", "2032-09-20", change(805, "Tables can be sorted"),
                    change(801, "Pages with many tables open again"))]


def summer():
    """One security entry in each version. The pages go online on June 7 and on June 28."""
    return [release("6.1", "2032-05-24", change(761, "Spaces can have a logo", "Themes"),
                    security(762, "Hidden comments stay hidden", "ADV-2032-05", "2032-06-07", "Comments")),
            release("6.2", "2032-06-14", change(771, "Pages open twice as fast"),
                    security(772, "Former members lose access at once", "ADV-2032-06", "2032-06-28"),
                    change(773, "Dark colours are easier to read", "Themes"))]


def only_in_the_older_one():
    """The page goes online on August 16."""
    return [release("6.4", "2032-08-02", *improvements(791, 792, 793, 794)),
            release("6.3", "2032-07-12", change(781, "Lists can have numbers"),
                    security(782, "Shared links can be taken back", "ADV-2032-07", "2032-08-16"))]


# Two digits after the dot -------------------------------------------------------------------------------

def long_history():
    return [release("7.9", "2033-04-04"), release("7.10", "2033-05-02"), release("7.2", "2032-10-04"),
            release("7.9.1", "2033-04-11"), release("7.11", "2033-06-06")]


def up_to_ten():
    return [release("9.12", "2033-08-01"), release("10.0", "2033-09-05"), release("9.8", "2033-06-06"),
            release("9.11", "2033-07-04")]


PROBES = {
    # The repository as it was.
    "file": lambda: observe(parse, FILE),
    "unknown_kind": lambda: refused(parse, FILE_WITH_TYPING_ERROR),
    "overview": lambda: observe(overview, every_state(), "version", "tickets", "advisories"),
    "overview_after_publishing": lambda: observe(overview_after_publishing, security_in_components()),
    "window": lambda: observe(whats_new, four_versions()),
    "window_of_one": lambda: observe(whats_new, four_versions(), versions=1),
    "forum": lambda: [observe(forum_post, item) for item in (five_improvements(), calendar())],
    "website": lambda: observe(version_page, menus()),
    "quarter": lambda: [observe(load("changelog.style").quarter, day) for day in
                        (date(2033, 8, 9), date(2033, 12, 31), date(2034, 1, 1))],
    # Notes.
    "notes": lambda: notes(calendar()),
    "notes_nothing": lambda: [notes(item) for item in nothing_to_show()],
    "components": lambda: observe(release_notes, three_components()),
    "components_quiet": lambda: observe(release_notes, quiet_component()),
    "components_thousands": lambda: notes_by_component(past_a_thousand()),
    # Security entries in everything that exists after the second turn.
    "security_notes": lambda: notes(calendar_security()),
    "security_notes_by_component": lambda: notes_by_component(security_in_components()),
    "security_notes_internal": lambda: notes(internal_security()),
    "security_notes_refused": lambda: refused(release_notes, no_advisory()),
    "security_window": lambda: observe(whats_new, [calendar_security(), security_in_components()]),
    "security_window_refused": lambda: refused(whats_new, [no_advisory(), calendar_security()]),
    "security_forum": lambda: observe(forum_post, security_at_the_end()),
    "security_forum_refused": lambda: refused(forum_post, no_advisory()),
    "security_website": lambda: observe(version_page, security_and_other_kinds()),
    "security_website_refused": lambda: refused(version_page, no_advisory()),
    # Newsletter.
    "newsletter": lambda: newsletter(spring(), "2032-02-20", "2032-03-31"),
    "newsletter_days": lambda: tickets(every_other_day(), "2032-04-03", "2032-04-07"),
    "newsletter_limit": lambda: [tickets(seven_changes(), "2032-04-30", "2032-05-31"),
                                 tickets(seven_changes(), "2032-04-30", "2032-05-31", limit=2)],
    "newsletter_nothing": lambda: observe(newsletter_lines, spring(), "2032-03-22", "2032-04-30"),
    "newsletter_how_many": lambda: [
        *[after_the_limit(seven_changes(), "2032-04-30", "2032-05-31", limit=limit) for limit in (5, 3, 6)],
        after_the_limit(summer(), "2032-05-17", "2032-06-21", limit=2)],  # With a page that is not online yet.
    "newsletter_exact_fit": lambda: observe(lambda: newsletter_lines(
        seven_changes(), "2032-04-30", "2032-05-31", limit=7)[-2:]),
    "newsletter_backport": lambda: newsletter(backport(), "2032-08-30", "2032-09-27"),
    # Security entries in the newsletter.
    "both_online": lambda: newsletter(summer(), "2032-05-17", "2032-07-05"),
    "online_today": lambda: newsletter(summer(), "2032-05-31", "2032-06-28"),
    "online_tomorrow": lambda: newsletter(summer(), "2032-05-31", "2032-06-27"),
    "one_online": lambda: newsletter(summer(), "2032-05-17", "2032-06-21"),
    "little_room": lambda: newsletter(only_in_the_older_one(), "2032-07-05", "2032-08-30", limit=3),
    "little_room_not_online": lambda: newsletter(only_in_the_older_one(), "2032-07-05", "2032-08-09", limit=1),
    "newsletter_refused": lambda: refused(newsletter_lines, [no_advisory()], "2031-11-03", "2031-11-30"),
    # Two digits after the dot.
    "order_overview": lambda: observe(lambda: [version for version, in overview(long_history(), "version")]),
    "order_window": lambda: observe(lambda: [version for version, *_ in whats_new(up_to_ten())]),
}
