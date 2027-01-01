import unittest

from ingestkit.jsonlines import read_objects
from ingestkit.table import Rejection


class ReadObjectsTest(unittest.TestCase):
    def test_lines_are_numbered_like_in_an_editor(self):
        rejected = []
        found = list(read_objects('{"id": 1}\n\n{"id": 2}\n[3]\n{"id": 4', rejected))
        self.assertEqual(found, [(1, {"id": 1}), (3, {"id": 2})])
        self.assertEqual(rejected, [Rejection(4, "not a JSON object"), Rejection(5, "not a JSON object")])


if __name__ == "__main__":
    unittest.main()
