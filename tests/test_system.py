"""Tests for the D6 system information endpoint (web/system.py). Run with: python -m unittest tests.test_system"""

import os
import unittest

from web import system


class SystemTests(unittest.TestCase):
    def test_versions_reports_the_libraries(self):
        versions = system.versions()
        self.assertTrue(versions["python"].startswith("3."))
        self.assertIn("django", versions)
        # lgpio is present or not, never a crash when it is missing.
        self.assertIn("lgpio", versions)

    def test_gpiochip_lists_the_chips_found(self):
        info = system.gpiochip()
        self.assertIsInstance(info["found"], list)
        for chip in info["found"]:
            self.assertIsInstance(chip, int)
        self.assertIsInstance(info["available"], bool)
        # reason is None when hardware is available, a string when it is not
        if info["available"]:
            self.assertIsNone(info["reason"])
        else:
            self.assertTrue(info["reason"])

    def test_serial_by_id_directory_and_devices(self):
        entry = system.serial_by_id()
        self.assertEqual(entry["dir"], os.environ.get("MCD_SERIAL_BY_ID_DIR", "/dev/serial/by-id"))
        self.assertIsInstance(entry["exists"], bool)
        self.assertIsInstance(entry["devices"], dict)

    def test_a_secret_value_is_never_returned(self):
        os.environ["DJANGO_SECRET_KEY"] = "super-secret-value-123"
        os.environ["DASHBOARD_TOKEN"] = "token-value-456"
        try:
            env = system.env_redacted()
            self.assertEqual(env["DJANGO_SECRET_KEY"], "[redacted]")
            self.assertEqual(env["DASHBOARD_TOKEN"], "[redacted]")
            self.assertNotIn("super-secret-value-123", str(env))
            self.assertNotIn("token-value-456", str(env))
            # A non-secret variable keeps its value.
            os.environ["MCD_SIMULATE"] = "1"
            env = system.env_redacted()
            self.assertEqual(env["MCD_SIMULATE"], "1")
        finally:
            del os.environ["DJANGO_SECRET_KEY"]
            del os.environ["DASHBOARD_TOKEN"]

    def test_step_time_has_an_average(self):
        from diag import DIAG_vRecordStepTime, DIAG_tStepTime, DIAG_vReset
        DIAG_vReset()  # clear any steps recorded by other tests
        DIAG_vRecordStepTime(100.0)
        DIAG_vRecordStepTime(150.0)
        step = DIAG_tStepTime()
        self.assertEqual(step["steps"], 2)
        self.assertEqual(step["max_ms"], 150.0)
        document = system.system()
        self.assertEqual(document["step_time"]["avg_ms"], 125.0)
        self.assertTrue(document["runtime_thread_alive"] in (True, False))

    def test_system_document_keys(self):
        document = system.system()
        for key in ("versions", "gpiochip", "serial_by_id", "pins", "runtime_thread_alive",
                    "steps", "step_time", "mode", "env"):
            self.assertIn(key, document)


if __name__ == "__main__":
    unittest.main()
