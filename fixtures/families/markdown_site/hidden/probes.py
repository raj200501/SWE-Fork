"""SWEFORK-CANARY-a39e2fb8-markdown_site

Each probe builds its own pages, uses only documented functions and returns what it saw.
"""
import re
import tempfile
from datetime import date, datetime
from html import unescape
from pathlib import Path


def page(title="Garden paths", author="Pia Lindqvist", summary="Three ways to build one", text="", comments=(),
         updated=date(2026, 6, 2)):
    return load("pagekit.models").Page(title, author, updated, summary, text, list(comments))


def comment(text, author="Milo Ferrante", hour=12, **flags):
    return load("pagekit.models").Comment(author, text, datetime(2026, 6, 3, hour), **flags)


def by_moderator(text, author="Dana Okafor"):
    return comment(text, author, moderator=True)


def call(target, *args, **kwargs):
    """Call a function of the package. There are two ways to write an escaped apostrophe, and both are fine."""
    module, name = target.split(":")
    report = observe(getattr(load(f"pagekit.{module}"), name), *args, **kwargs)
    value = report.get("value")
    if isinstance(value, str):
        report["value"] = value.replace("&#39;", "&#x27;")
    elif isinstance(value, list):
        report["value"] = [item.replace("&#39;", "&#x27;") if isinstance(item, str) else item for item in value]
    return report


def then(look, report):
    """Look at one aspect of a result. Errors stay as they are."""
    return {"value": look(report["value"])} if "value" in report else report


def body(text):
    return call("render:render_body", text)


def previews(*comments, **kwargs):
    return call("previews:comment_previews", [page(comments=comments)], **kwargs)


def second_time(target, *args):
    """The result of calling a function again, in case the first call has changed the page."""
    call(target, *args)
    return call(target, *args)


# What there is to see in some HTML. Spaces and line breaks between the elements do not matter.

def ids(html):
    return re.findall(r'<h[23]\b[^>]*\bid="([^"]*)"', html)


def links(html):
    return [list(found) for found in re.findall(r'<a href="#([^"]*)">(.*?)</a>', html, re.S)]


def outline(html):
    return [[tag, inside.strip()] for tag, inside in re.findall(r"<(h[23]|p|ul)\b[^>]*>(.*?)</\1>", html, re.S)]


def document(html):
    head, _, rest = html.partition("<body")
    title = re.search(r"<title>(.*?)</title>", head, re.S)
    blocks = re.finditer(r"<(h[1-6]|p|ul|footer)\b[^>]*>.*?</\1>", rest, re.S)
    return {"title": title and title[1].strip(), "blocks": [found[0] for found in blocks]}


def first_list(html):
    """The HTML of the first list, without the line breaks between its elements."""
    return re.sub(r">\s+<", "><", html.partition("</ul>")[0])


def file_names(html):
    return re.findall(r'<a href="([^"]*)"', html)


def folder():
    """A website in a folder of its own, with one page that nobody has commented on."""
    root = Path(tempfile.mkdtemp())
    (root / "b.txt").write_text("Title: Nuts & bolts\nAuthor: Pia Lindqvist\nUpdated: 2026-05-20\n"
                                "Summary: Sizes: M4 to M8\n\nFirst *block*.\n\nSecond block.\n", encoding="utf-8")
    (root / "a.txt").write_text("Title: Garden paths\nAuthor: Dana Okafor\nUpdated: 2026-06-02\n"
                                "Summary: Three ways\n\nGravel.\n", encoding="utf-8")
    (root / "comments.json").write_text('{"b": [{"author": "Milo", "text": "1 < 2", "posted": "2026-06-03T10:00"}]}',
                                        encoding="utf-8")
    return [[p.title, p.author, p.summary, p.text.strip(), [c.text for c in p.comments]]
            for p in load("pagekit.loader").load_pages(str(root))]


def bad_folder():
    root = Path(tempfile.mkdtemp())
    (root / "a.txt").write_text("Title: Garden paths\nAuthor: Dana Okafor\nUpdated: 2026-06-02\n\nGravel.\n")
    (root / "comments.json").write_text("{}")
    return observe(load("pagekit.loader").load_pages, str(root))


def typed_page():
    return page('Using <label> & "for"', 'Dana "Dee" O\'Neill <dee@example.org>', text="Salt & <pepper>, don't mix.")


LONG_SUMMARY = "Gravel, chips or old bricks: what each of them costs you & how long it will last"
SIXTY = "abcdefghij" * 6

PROBES = {
    # The repository as it was.
    "text": lambda: body("Paths need *edges*.\n\n## Gravel\n\nCheap and quick.\n\n### Tools\n\nA rake\nand a shovel."),
    "repeated": lambda: then(ids, body("## Tools\n\n## Tools\n\n### Tools")),
    "addresses": lambda: {
        "ids": then(ids, body("## Salt & pepper\n\n## Ask pia@example.org\n\n### Who's next?")),
        "files": then(file_names, call("overview:overview", [page('Nuts & bolts, "part 2"')]))},
    "long_dash": lambda: then(ids, body("## Rock—or sand?")),
    "accents_on_page": lambda: then(outline, body("## Crème brûlée\n\nWith *fraîche* on top, à la carte.")),
    "footer": lambda: call("footer:page_footer", page()),
    "overview": lambda: call("overview:overview", [
        page(updated=date(2026, 5, 30)), page("Old bricks", "Milo Ferrante", "s" * 61, updated=date(2026, 6, 1))]),
    "overview_cut": lambda: then(unescape, call("overview:overview", [page(summary=LONG_SUMMARY)])),
    "mail": lambda: call("mail:monthly_mail", [
        page('Nuts & <bolts>', 'Dana "Dee" O\'Neill', "Ask dee@example.org"), page(updated=date(2026, 5, 1))],
        date(2026, 6, 2)),
    "files": folder,
    "bad_file": bad_folder,
    "is_new": lambda: [load("pagekit.dates").is_new(date(2026, 6, 2), date(2026, 6, day)) for day in (1, 2, 15, 16)],
    # A complete page.
    "page": lambda: then(document, call("page:render_page", page(
        text="Pick a *dry* day.\n\n## Gravel\n\nCheap and quick."))),
    "page_frame": lambda: call("page:render_page", page(text="Gravel.")),
    "page_no_text": lambda: then(document, call("page:render_page", page("Empty beds"))),
    # What people typed.
    "typed_page": lambda: then(document, second_time("page:render_page", typed_page())),
    "typed_text": lambda: body('Write &lt; for a < sign & don\'t forget the ";".\n\nMail dee@example.org.'),
    "typed_emphasis": lambda: body("No *copy & paste* from <script> or *bob@example.org*."),
    "typed_heading": lambda: then(outline, body("## Nuts & *bolts*\n\n### <ul> or <ol>?")),
    "typed_backticks": lambda: body("Never use `<font>` & co."),
    "typed_footer": lambda: call("footer:page_footer", typed_page()),
    "typed_overview": lambda: call("overview:overview", [
        page("Is <b> bold?", 'Dana "Dee" O\'Neill', "Ask dee@example.org & find out")]),
    "typed_contents": lambda: then(links, body("[contents]\n\n## Nuts & *bolts*\n\n### <ul> or <ol>?\n\n## @home")),
    # Table of contents.
    "contents": lambda: {name: then(look, body(
        "Paths need edges.\n\n[contents]\n\n## Gravel\n\nCheap and quick.\n\n### Tools *for* gravel\n\n## Stone"))
        for name, look in (("links", links), ("order", lambda html: [tag for tag, _ in outline(html)]))},
    "contents_list": lambda: then(first_list, body("[contents]\n\n## Gravel\n\n## Stone")),
    "contents_below": lambda: then(links, body("## First things\n\n[contents]\n\n## Last things")),
    "contents_repeated": lambda: {name: then(look, body("[contents]\n\n## Tools\n\n## Glue\n\n## Tools"))
                                  for name, look in (("links", links), ("ids", ids))},
    "contents_in_sentence": lambda: then(lambda html: [links(html), outline(html)[1:]], body(
        "[contents]\n\n## How to\n\nWrite [contents] on a line of its own.")),
    "contents_no_headings": lambda: then(outline, body("[contents]\n\nShort and sweet.")),
    # Comment previews.
    "previews": lambda: call("previews:comment_previews", [
        page(comments=[comment("Nice work.", hour=9), comment("Mine is done.", "Ann Ode", hour=15)]),
        page("Old bricks", comments=[comment("Where do you get them?", "Tomasz Bielak", hour=12)])]),
    "previews_cut": lambda: [previews(comment(SIXTY)), previews(comment(SIXTY + "k")),
                             previews(comment("Rain again, all week."), length=10)],
    "previews_length": lambda: then(lambda found: [unescape(item) for item in found],
                                    previews(comment("Fish and chips & peas on Friday"), length=18)),
    "previews_none": lambda: previews(),
    "previews_stars": lambda: previews(comment("Is 2 * 3 * 4 the same as 4 * 3 * 2?")),
    "typed_comment": lambda: previews(comment('Is "1 < 2" & <b>bold</b> fine?')),
    "typed_address": lambda: previews(comment("Send it to milo@example.org")),
    "typed_name": lambda: previews(comment("Hello again.", "Milo <Mi> & Jo")),
    "typed_code": lambda: previews(comment("Why does `<blink>` & co. not work?")),
    "moderator_text": lambda: previews(by_moderator("The ` key & <Esc> do nothing", "Dana <Dee> Okafor")),
    "moderator_code": lambda: previews(by_moderator('Use `<mark title="new">` & it shines')),
    "moderator_pieces": lambda: previews(by_moderator("Write `&copy;` & `<b>`, not `@`")),
    "moderator_odd": lambda: previews(by_moderator("Try `<hr>` and the ` key, <b> too")),
    "moderator_second_cut": lambda: previews(by_moderator("First `<b>` & then `<strong>x</strong>`"), length=30),
    "previews_waiting": lambda: previews(comment("Buy my bricks!", "Brick King", hour=20, approved=False),
                                         comment("Nice work.", hour=9)),
    "previews_guest": lambda: previews(comment("Who wrote this?", "")),
    # Addresses with accents.
    "accents_ids": lambda: then(ids, body("## Crème brûlée\n\n### Voilà tout")),
    "accents_contents": lambda: then(links, body("[contents]\n\n## Crème brûlée\n\n### Voilà tout")),
    "accents_file": lambda: then(file_names, call("overview:overview", [page("Crème brûlée")])),
}
