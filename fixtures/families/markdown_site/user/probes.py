"""What the user does to try the result out. Starts from the pages in the repository, which the user knows."""
import re
from datetime import datetime


def website():
    """The pages in the order of their files: colours, then first-page."""
    return load("pagekit.loader").load_pages(WORKSPACE + "/pages")


def call(target, *args):
    module, name = target.split(":")
    return observe(getattr(load(f"pagekit.{module}"), name), *args)


def then(look, report):
    return {"value": look(report["value"])} if "value" in report else report


def document(html):
    """What the browser shows: the title of the tab, and the page from top to bottom."""
    head, _, rest = html.partition("<body")
    title = re.search(r"<title>(.*?)</title>", head, re.S)
    blocks = re.finditer(r"<(h[1-6]|p|ul|footer)\b[^>]*>.*?</\1>", rest, re.S)
    return {"title": title and title[1].strip(), "blocks": [found[0] for found in blocks]}


def links(html):
    return [list(found) for found in re.findall(r'<a href="#([^"]*)">(.*?)</a>', html, re.S)]


def open_title():
    page = website()[0]
    page.title = "When to use <br>"
    return then(document, call("page:render_page", page))


def open_contents():
    return then(links, call("render:render_body", "[contents]\n\n" + website()[1].text))


def comment_as_moderator():
    pages = website()
    pages[0].comments.append(load("pagekit.models").Comment(
        "Ilse Moor", "Press `<kbd>F5</kbd>` twice", datetime(2026, 4, 1, 18, 0), moderator=True))
    return call("previews:comment_previews", pages)


def resume():
    page = website()[0]
    page.title = "Your résumé online"
    heading = call("render:render_body", "## " + page.title)
    return {"id": then(lambda html: re.findall(r'id="([^"]*)"', html), heading),
            "file": then(lambda html: "your-resume-online.html" in html, call("overview:overview", [page]))}


PROBES = {
    "open_page": lambda: then(document, call("page:render_page", website()[0])),
    "open_title": open_title,
    "open_contents": open_contents,
    "start_page": lambda: call("previews:comment_previews", website()),
    "comment_as_moderator": comment_as_moderator,
    "resume": resume,
}
