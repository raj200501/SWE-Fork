import unittest
from datetime import date
from pathlib import Path

from pagekit.footer import page_footer
from pagekit.loader import load_pages
from pagekit.mail import monthly_mail
from pagekit.overview import overview
from pagekit.teaser import teaser

PAGES = Path(__file__).parent.parent / "pages"


class WebsiteTest(unittest.TestCase):
    def setUp(self):
        self.pages = load_pages(str(PAGES))

    def test_pages_and_comments(self):
        self.assertEqual([(page.title, len(page.comments)) for page in self.pages],
                         [("Choosing colours", 2), ("Your first web page", 3)])

    def test_overview_starts_with_the_latest_page(self):
        self.assertEqual(overview(self.pages).splitlines()[1],
                         '<li><a href="your-first-web-page.html" title="by Ilse Moor">Your first web page</a>: '
                         'What you need, and how to see your page in the browser</li>')

    def test_footer(self):
        self.assertEqual(page_footer(self.pages[0]),
                         "<footer>Written by Ravi Sundaram, last changed on 3 February 2026</footer>")

    def test_mail_has_only_new_pages(self):
        self.assertEqual(monthly_mail(self.pages, date(2026, 3, 1)),
                         "New on our website:\n\nYour first web page (by Ilse Moor)\n"
                         "What you need, and how to see your page in the browser\n"
                         "https://club.example.org/your-first-web-page.html\n")

    def test_teaser(self):
        self.assertEqual(teaser("one two three", 7), "one two...")


if __name__ == "__main__":
    unittest.main()
