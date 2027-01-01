import unittest
from pathlib import Path

from gatekeeper.traffic import read_traffic
from gatekeeper.usage import hourly_usage

SAMPLE = Path(__file__).parent.parent / "data" / "traffic.csv"


class UsageTest(unittest.TestCase):
    def test_counts_the_requests_of_one_tenant(self):
        first = hourly_usage(read_traffic(str(SAMPLE)), "lakeside")[0]
        self.assertEqual((first.requests, first.received), (2, 382))

    def test_no_requests(self):
        self.assertEqual(hourly_usage([], "lakeside"), [])


if __name__ == "__main__":
    unittest.main()
