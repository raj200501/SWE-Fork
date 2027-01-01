import unittest

from settingskit.errors import ConfigError
from settingskit.parser import parse
from settingskit.writer import to_text


class ParseTest(unittest.TestCase):
    def test_comments_and_quotes(self):
        text = '# a page\n[page]\ntitle = "Hello # you"  # a note\nwidth = 80 # wide\n'
        self.assertEqual(parse(text), {"page": {"title": "Hello # you", "width": "80"}})

    def test_error_has_the_line(self):
        with self.assertRaisesRegex(ConfigError, "line 2"):
            parse("[page]\nwidth\n")


class ToTextTest(unittest.TestCase):
    def test_quotes_only_where_needed(self):
        sections = {"page": {"title": "Hello # you", "width": "80"}, "log": {"level": "info"}}
        self.assertEqual(to_text(sections), '[page]\ntitle = "Hello # you"\nwidth = 80\n\n[log]\nlevel = info\n')


if __name__ == "__main__":
    unittest.main()
