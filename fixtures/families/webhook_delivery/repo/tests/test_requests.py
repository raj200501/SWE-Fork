import unittest
from pathlib import Path

from hookline.archive import LOG_SERVER, archive
from hookline.endpoints import Endpoint, UnknownEndpoint, load_registry
from hookline.notices import announce
from hookline.onboarding import NotAccepted, register
from hookline.ping import ping
from hookline.transport import FakeTransport

DATA = Path(__file__).parent.parent / "data"


def nobody(url, headers, body):
    return 0


class RequestsTest(unittest.TestCase):
    def setUp(self):
        self.registry = load_registry(str(DATA / "endpoints.json"))
        self.transport = FakeTransport()

    def test_ping(self):
        self.assertTrue(ping(self.transport, self.registry.get("lamps")))
        self.assertFalse(ping(FakeTransport(nobody), self.registry.get("lamps")))
        self.assertEqual(self.transport.sent[0].body, b'{"type":"ping"}')

    def test_notices_go_out_one_second_apart(self):
        self.assertEqual(announce(self.transport, self.registry, "We are offline on Sunday."), [])
        self.assertEqual([entry.at for entry in self.transport.sent], [0, 1, 2, 3])

    def test_a_new_endpoint_has_to_accept_the_greeting(self):
        oak = Endpoint("oak", "https://oak.example.com/", "oak-91")
        with self.assertRaises(NotAccepted):
            register(FakeTransport(nobody), self.registry, oak)
        with self.assertRaises(UnknownEndpoint):
            self.registry.get("oak")
        register(self.transport, self.registry, oak)
        self.assertIs(self.registry.get("oak"), oak)

    def test_archive(self):
        ping(self.transport, self.registry.get("mill"))
        self.assertTrue(archive(self.transport, self.transport.sent))
        self.assertEqual(self.transport.sent[-1].url, LOG_SERVER)
        self.assertEqual(self.transport.sent[-1].body,
                         b'{"at":0.0,"status":200,"url":"https://mill.example.org/in"}\n')


if __name__ == "__main__":
    unittest.main()
