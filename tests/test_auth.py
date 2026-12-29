"""D8: the optional dashboard token (tests/test_auth.py)."""

import os
import unittest

from django.test import Client

from web import auth

TOKEN = "a-test-dashboard-token"


class TokenTests(unittest.TestCase):
    def setUp(self):
        self.saved = os.environ.get(auth.TOKEN_ENV)
        os.environ[auth.TOKEN_ENV] = TOKEN

    def tearDown(self):
        if self.saved is None:
            os.environ.pop(auth.TOKEN_ENV, None)
        else:
            os.environ[auth.TOKEN_ENV] = self.saved

    def test_open_when_not_configured(self):
        os.environ.pop(auth.TOKEN_ENV, None)
        client = Client()
        response = client.post("/api/outputs/off/")
        self.assertEqual(response.status_code, 200)

    def test_post_needs_the_token(self):
        client = Client()
        response = client.post("/api/outputs/off/")
        self.assertEqual(response.status_code, 401)
        self.assertNotIn(TOKEN, response.content.decode())

    def test_header_and_body_are_accepted(self):
        client = Client()
        response = client.post("/api/outputs/off/", headers={auth.HEADER: TOKEN})
        self.assertEqual(response.status_code, 200)
        response = client.post("/api/outputs/off/", {"token": TOKEN})
        self.assertEqual(response.status_code, 200)

    def test_wrong_token_is_refused(self):
        client = Client()
        response = client.post("/api/outputs/off/", headers={auth.HEADER: TOKEN + "x"})
        self.assertEqual(response.status_code, 401)

    def test_export_needs_the_token_and_sets_the_cookie(self):
        client = Client()
        response = client.get("/api/export/logs.txt/")
        self.assertEqual(response.status_code, 401)
        response = client.get("/api/export/logs.txt/", headers={auth.HEADER: TOKEN})
        self.assertEqual(response.status_code, 200)
        self.assertIn(auth.COOKIE, response.cookies)
        # The cookie is enough for the next request (the browser keeps working).
        response = client.get("/api/export/logs.txt/")
        self.assertEqual(response.status_code, 200)

    def test_read_only_queries_stay_open(self):
        client = Client()
        for url in ("/api/logs/?level=INFO", "/api/packets/", "/api/sensors/history/?seconds=60",
                    "/api/system/", "/api/state/"):
            self.assertEqual(client.get(url).status_code, 200, url)

    def test_the_token_value_is_never_returned(self):
        client = Client()
        response = client.get("/api/export/logs.txt/")
        if response.status_code == 401:
            body = response.content.decode()
        else:
            body = response.content.decode("utf-8", "replace")
        self.assertNotIn(TOKEN, body)
        snapshot = client.get("/api/system/").json()
        self.assertEqual(snapshot["env"][auth.TOKEN_ENV], "[redacted]")


if __name__ == "__main__":
    unittest.main()
