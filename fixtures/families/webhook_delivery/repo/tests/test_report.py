import unittest

from hookline.endpoints import Endpoint, Registry
from hookline.report import success_rate, troubled
from hookline.transport import FakeTransport


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.oak = Endpoint("oak", "https://oak.example.com/a", "oak-91")
        self.elm = Endpoint("elm", "https://elm.example.com/b", "elm-17")
        answers = iter([200, 503, 204, 200])
        transport = FakeTransport(lambda url, headers, body: next(answers))
        for _ in range(4):
            transport.post(self.oak.url, {}, b"{}")
        self.sent = transport.sent

    def test_success_rate(self):
        self.assertEqual(success_rate(self.sent, self.oak), 0.75)
        self.assertIsNone(success_rate(self.sent, self.elm))

    def test_only_live_endpoints_are_troubled(self):
        copy = Endpoint("copy", self.oak.url, "copy-40", "staging")
        self.assertEqual(troubled(self.sent, Registry([self.elm, copy, self.oak])), ["oak"])


if __name__ == "__main__":
    unittest.main()
