"""D7: read-only query endpoints and exports (tests/test_exports.py).

The important test is the redaction one: a known secret value must not appear in any export, as text
or inside the zip.
"""

import io
import os
import unittest
import zipfile

import diag
from django.test import Client

from app import node
from diag import DIAG_vRecordPacket, DIAG_vRecordSensor, _record
from web import exports as exporter


class QueryTests(unittest.TestCase):
    def setUp(self):
        for name in ("events", "packets", "sensor", "vibration"):
            diag_ring(name).clear()

    def tearDown(self):
        pass

    def test_logs_filters_level_and_q(self):
        _record("events", {"id": 1, "time": "2026-12-03T10:00:00+00:00", "level": "INFO",
                            "logger": "jobs", "message": "test buzzer_led: PASS"})
        _record("events", {"id": 2, "time": "2026-12-03T10:01:00+00:00", "level": "WARNING",
                           "logger": "alr", "message": "alert level 3"})
        status, payload = exporter.logs_query({"level": "WARNING"})
        self.assertEqual(status, 200)
        self.assertEqual([row["level"] for row in payload["rows"]], ["WARNING"])
        status, payload = exporter.logs_query({"q": "buzzer"})
        self.assertEqual(len(payload["rows"]), 1)

    def test_packets_filter_by_result(self):
        _record("packets", {"id": 1, "time": "2026-12-03T10:00:00+00:00", "radio": "mesh",
                            "direction": "rx", "result": "ok"})
        _record("packets", {"id": 2, "time": "2026-12-03T10:00:01+00:00", "radio": "zigbee",
                            "direction": "tx", "result": "bad_crc"})
        status, payload = exporter.packets_query({"result": "bad_crc"})
        self.assertEqual(len(payload["rows"]), 1)
        self.assertEqual(payload["rows"][0]["radio"], "zigbee")

    def test_sensor_history_by_seconds(self):
        old = {"time": "2026-12-03T09:00:00+00:00", "distance_cm": 40, "valid": True}
        recent = {"time": diag._now_iso(), "distance_cm": 50, "valid": True}
        DIAG_vRecordSensor(old)
        DIAG_vRecordSensor(recent)
        status, payload = exporter.sensor_history({"seconds": 60})
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["rows"]), 1)

    def test_export_header_has_time_mode_commit(self):
        status, payload = exporter.export("logs.txt", {})
        self.assertEqual(status, 200)
        header = payload["body"].splitlines()[0]
        for part in (payload["meta"]["exported"], payload["meta"]["mode"]):
            self.assertIn(part, header)
        self.assertEqual(payload["meta"]["commit"], diag.git_commit())


class RedactionTests(unittest.TestCase):
    SECRET = "super-secret-hmac-key-value"

    def setUp(self):
        os.environ["MESH_HMAC_KEY"] = self.SECRET
        for name in ("events", "packets", "sensor", "vibration"):
            diag_ring(name).clear()
        _record("events", {"id": 1, "time": diag._now_iso(), "level": "INFO",
                       "logger": "jobs", "message": "key %s used" % self.SECRET})
        _record("packets", {"id": 1, "time": diag._now_iso(), "radio": "mesh", "direction": "rx",
                            "source": "nodeA", "dest": self.SECRET, "portnum": 0, "size": 4,
                            "result": "ok", "raw_hex": "00"})
        _record("sensor", {"time": diag._now_iso(), "distance_cm": 10, "valid": True,
                           "status": self.SECRET, "level": 2, "echo_us": 60, "measure_ms": 30})
        _record("vibration", {"time": diag._now_iso(), "edges": 1, "state": self.SECRET})

    def tearDown(self):
        os.environ.pop("MESH_HMAC_KEY", None)

    def test_no_export_contains_the_secret(self):
        for kind in exporter.EXPORT_KINDS:
            status, payload = exporter.export(kind, {})
            self.assertEqual(status, 200, kind)
            body = payload["body"]
            if isinstance(body, bytes):
                body = body.decode("utf-8", "replace")
            self.assertNotIn(self.SECRET, body, "%s leaks the secret" % kind)
            if kind in ("logs.txt", "logs.jsonl", "packets.csv", "sensors.csv", "tests.json"):
                self.assertIn("[redacted]", body, "%s is not redacted" % kind)

    def test_bundle_zip_has_a_csv_per_kind(self):
        status, payload = exporter.export("bundle.zip", {})
        self.assertEqual(status, 200)
        with zipfile.ZipFile(io.BytesIO(payload["body"])) as archive:
            names = archive.namelist()
            for kind in ("events.csv", "packets.csv", "sensor.csv", "vibration.csv", "system.json"):
                self.assertIn(kind, names)
            text = archive.read("events.csv").decode("utf-8")
            self.assertNotIn(self.SECRET, text)

    def test_http_export_endpoint(self):
        client = Client()
        response = client.get("/api/export/packets.csv/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        response = client.get("/api/logs/?level=INFO")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("meta", payload)
        response = client.get("/api/export/nope.csv/")
        self.assertEqual(response.status_code, 404)


def diag_ring(name):
    import diag

    return diag._rings[name]


if __name__ == "__main__":
    unittest.main()
