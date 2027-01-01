import unittest

from cachebox.pages import drop_page, show_page
from cachebox.recent import note_visit, recent_paths
from cachebox.request import Request
from cachebox.slowstore import SlowStore
from cachebox.tiered import TieredCache

INES = Request("maple", "ines")


class PagesTest(unittest.TestCase):
    def setUp(self):
        self.cache = TieredCache(SlowStore(), lambda: 0)
        self.versions = iter(["first", "second"])

    def show(self):
        return show_page(self.cache, INES, "/welcome", lambda request, path: next(self.versions))

    def test_page_is_rendered_once(self):
        self.assertEqual([self.show(), self.show()], ["first", "first"])

    def test_edited_page_is_rendered_again(self):
        self.show()
        drop_page(self.cache, INES, "/welcome")
        self.assertEqual(self.show(), "second")

    def test_last_opened_page_comes_first(self):
        for path in ("/welcome", "/holidays", "/welcome"):
            note_visit(self.cache, INES, path)
        self.assertEqual(recent_paths(self.cache, INES), ["/welcome", "/holidays"])


if __name__ == "__main__":
    unittest.main()
