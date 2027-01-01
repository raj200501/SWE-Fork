import unittest

from pagekit.render import render_body
from pagekit.slugs import slugify


class RenderTest(unittest.TestCase):
    def test_one_line_per_block(self):
        self.assertEqual(render_body("Hello *you*.\n\n## What is next\n\nBye."),
                         '<p>Hello <em>you</em>.</p>\n<h2 id="what-is-next">What is next</h2>\n<p>Bye.</p>')

    def test_same_heading_twice(self):
        self.assertEqual(render_body("### More\n\n### More"), '<h3 id="more">More</h3>\n<h3 id="more-2">More</h3>')

    def test_slug(self):
        self.assertEqual(slugify("My first page, part 2!"), "my-first-page-part-2")


if __name__ == "__main__":
    unittest.main()
