import json
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from ai_assistant.services.mobile_view_server import MobileViewServer


class MobileViewServerTest(unittest.TestCase):
    def setUp(self):
        self.server = MobileViewServer("127.0.0.1", 0, "test-access-token")
        self.server.start()

    def tearDown(self):
        self.server.stop()

    def test_rejects_requests_without_access_token(self):
        with self.assertRaises(HTTPError) as error:
            urlopen(f"http://127.0.0.1:{self.server.port}/", timeout=2)

        self.assertEqual(error.exception.code, 403)

    def test_serves_and_updates_latest_response(self):
        self.server.update_response("A study response")

        with urlopen(
            f"http://127.0.0.1:{self.server.port}/api/latest?token=test-access-token",
            timeout=2,
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))

        self.assertEqual(payload["text"], "A study response")
        self.assertEqual(payload["sequence"], 1)


if __name__ == "__main__":
    unittest.main()
