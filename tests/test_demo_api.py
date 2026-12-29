"""Tests for the demo endpoints (Prompt 3, T18): start, stop, status through the API.

The runtime thread is not running in a unit test, so the API must refuse instead of
pretending the demo ran — that is what these tests check.
"""

import unittest

from app import demo
from web import api


class DemoApiTests(unittest.TestCase):
    def setUp(self):
        demo.state["running"] = False
        demo.state["steps"] = []

    def test_demo_start_refused_when_runtime_not_running(self):
        status, body = api.demo_start()
        self.assertEqual(status, 503, body)
        self.assertIn("runtime", body["error"])

    def test_demo_status_shape(self):
        status, body = api.demo_status()
        self.assertEqual(status, 200)
        self.assertEqual(sorted(body), ["running", "started_at", "steps", "summary"])
        self.assertFalse(body["running"])
        self.assertEqual(body["steps"], [])

    def test_demo_stop_refused_when_not_running(self):
        status, body = api.demo_stop()
        self.assertEqual(status, 400, body)

    def test_demo_is_a_job_the_api_can_queue(self):
        status, body = api.tests_list()
        self.assertIn("demo", body["jobs"])


if __name__ == "__main__":
    unittest.main()
