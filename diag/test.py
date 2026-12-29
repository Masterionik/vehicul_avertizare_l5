"""DIAG tests (Prompt 2, D1-D7). Run with: python -m unittest diag.test"""

import json
import logging
import os
import tempfile
import unittest
import zipfile
import io

import diag
from tests.test_layers import ALLOWED


class LayerRuleTests(unittest.TestCase):
    def test_diag_imports_no_other_layer(self):
        self.assertEqual(ALLOWED.get("diag", set()), set())

    def test_layers_may_call_diag(self):
        self.assertIn("diag", ALLOWED["app"])
        self.assertIn("diag", ALLOWED["web"])


class DiagTestBase(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        os.environ["AVS_DATA_DIR"] = self.data
        diag.DIAG_vReset()
        self.root = logging.getLogger()
        for handler in list(self.root.handlers):          # a fresh handler for this temp dir
            self.root.removeHandler(handler)
        self.root._avs_diag = False
        self.handler = diag.setup_logging()

    def tearDown(self):
        self.handler.close()
        logging.getLogger().removeHandler(self.handler)
        os.environ.pop("AVS_DATA_DIR", None)


class LogRingTests(DiagTestBase):
    def test_events_go_to_the_ring_and_the_file(self):
        diag.DIAG_vLog("runtime started")
        diag.DIAG_vLog("step error: boom", "WARNING")
        rows = diag.DIAG_lEvents()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["level"], "WARNING")            # newest first
        path = os.path.join(self.data, "logs", "avs.log")
        self.assertTrue(os.path.isfile(path), "handler writes to %s" % path)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("step error: boom", text)

    def test_ring_is_bounded_to_2000_records(self):
        for i in range(diag.LOG_RING_MAX + 50):
            diag.DIAG_vLog("line %d" % i)
        self.assertEqual(len(diag.DIAG_lEvents()), diag.LOG_RING_MAX)
        self.assertEqual(diag.ring_stats()["events"], diag.LOG_RING_MAX)

    def test_records_come_from_every_project_logger(self):
        logging.getLogger("sdc.packets").warning("radio disconnected")
        rows = diag.DIAG_lEvents()
        self.assertEqual(rows[0]["logger"], "sdc.packets")
        self.assertEqual(rows[0]["message"], "radio disconnected")
        self.assertEqual(rows[0]["id"], 1)

    def test_level_can_be_changed_at_runtime(self):
        self.assertEqual(diag.DIAG_tLevel(), "INFO")
        diag.DIAG_vLog("debug line", "DEBUG")
        self.assertEqual(diag.DIAG_lEvents(), [])            # DEBUG is filtered while level is INFO
        diag.DIAG_vSetLevel("DEBUG")
        diag.DIAG_vLog("debug line", "DEBUG")
        self.assertEqual(len(diag.DIAG_lEvents()), 1)
        diag.DIAG_vSetLevel("INFO")

    def test_rotation_keeps_the_files(self):
        for _ in range(6000):                                   # past LOG_MAX_BYTES (1 MB)
            diag.DIAG_vLog("x" * 200)
            diag.DIAG_vLog("x" * 200)
        files = diag.log_files()
        self.assertGreater(len(files), 1)
        self.assertLessEqual(len(files), diag.LOG_KEEP_FILES + 1)   # the current file plus LOG_KEEP_FILES backups
        sizes = [os.path.getsize(os.path.join(self.data, "logs", name)) for name in files]
        self.assertTrue(all(size <= diag.LOG_MAX_BYTES + 4096 for size in sizes[1:]))   # rotate at the threshold, then write
        rotated = diag.read_log_file(files[1], limit=5)
        self.assertTrue(rotated)

    def test_setup_logging_twice_adds_one_handler(self):
        self.assertIs(diag.setup_logging(), self.handler)
        self.assertEqual(len([h for h in logging.getLogger().handlers if h is self.handler]), 1)

    def test_level_filter(self):
        diag.DIAG_vLog("info line")
        diag.DIAG_vLog("warning line", "WARNING")
        self.assertEqual([r["message"] for r in diag.DIAG_lEvents(level="WARNING")], ["warning line"])

    def test_query_filters(self):
        diag.DIAG_vLog("radio disconnected", "WARNING")
        first = diag.DIAG_lEvents()[0]["id"]
        diag.DIAG_vLog("level 0 -> 1")
        self.assertEqual([r["message"] for r in diag.DIAG_lEvents(q="disconnected")], ["radio disconnected"])
        self.assertEqual([r["message"] for r in diag.DIAG_lEvents(since_id=first)], ["level 0 -> 1"])
        self.assertEqual(diag.DIAG_lEvents(limit=1), [{
            "id": 2, "time": diag.DIAG_lEvents()[0]["time"], "level": "INFO",
            "logger": "avs.diag", "message": "level 0 -> 1"}])


class RingTests(DiagTestBase):
    def test_packet_ring_keeps_the_last_500(self):
        for i in range(diag.RING_MAX["packets"] + 20):
            diag.DIAG_vRecordPacket({"id": i, "time": "t", "radio": "mesh", "direction": "rx",
                                     "source": "0x1", "dest": "0xFFFF", "portnum": 1, "size": 14,
                                     "raw_hex": "7ea5", "decoded": {}, "result": "ok"})
        rows = diag.DIAG_lPackets()
        self.assertEqual(len(rows), diag.RING_MAX["packets"])
        self.assertEqual(rows[0]["id"], diag.RING_MAX["packets"] + 19)      # newest first

    def test_packet_filter_by_radio_and_direction(self):
        diag.DIAG_vRecordPacket({"radio": "mesh", "direction": "tx", "id": 1})
        diag.DIAG_vRecordPacket({"radio": "zigbee", "direction": "rx", "id": 2})
        self.assertEqual([r["id"] for r in diag.DIAG_lPackets(radio="mesh")], [1])
        self.assertEqual([r["id"] for r in diag.DIAG_lPackets(direction="rx")], [2])

    def test_sensor_history_is_bounded_to_10_minutes(self):
        self.assertEqual(diag.RING_MAX["sensor"], 6000)        # 10 min at one sample per 100 ms step
        for i in range(diag.RING_MAX["sensor"] + 30):
            diag.DIAG_vRecordSensor({"time": i, "distance_cm": 100, "valid": True,
                                     "status": "valid", "level": 1})
        self.assertEqual(len(diag.DIAG_lSensor()), diag.RING_MAX["sensor"])

    def test_sensor_entry_keeps_echo_and_measure_times(self):
        diag.DIAG_vRecordSensor({"distance_cm": 42, "valid": True, "status": "valid", "level": 1,
                                 "echo_us": 2436.0, "measure_ms": 12.4})
        row = diag.DIAG_lSensor()[0]
        self.assertEqual((row["echo_us"], row["measure_ms"]), (2436.0, 12.4))
        self.assertIn("echo_us", diag.CSV_COLUMNS["sensor"])

    def test_vibration_buckets_are_one_per_second(self):
        for i in range(diag.RING_MAX["vibration"] + 10):
            diag.DIAG_vRecordVibration(3, "armed", now_s=i)
        rows = diag.DIAG_lVibration()
        self.assertEqual(len(rows), diag.RING_MAX["vibration"])
        self.assertEqual(rows[0]["time"], diag.RING_MAX["vibration"] + 9)    # newest first

    def test_step_time_and_slow_steps(self):
        diag.DIAG_vRecordStepTime(12.5)
        diag.DIAG_vRecordStepTime(120.0)
        diag.DIAG_vRecordStepTime(700.0)
        stats = diag.DIAG_tStepTime()
        self.assertEqual(stats["last_ms"], 700.0)
        self.assertEqual(stats["max_ms"], 700.0)
        self.assertEqual(stats["slow_steps"], 2)          # D3: slower than the nominal 100 ms
        self.assertEqual(diag._SLOW_STEP_MS, 100.0)

    def test_pin_snapshot_cache(self):
        diag.DIAG_vRecordPinSnapshot({"BUZZER": 1, "LED": 0})
        self.assertEqual(diag.DIAG_tPins(), {"BUZZER": 1, "LED": 0})
        diag.DIAG_vReset()
        self.assertEqual(diag.DIAG_tPins(), {})

    def test_export_formats(self):
        diag.DIAG_vLog("hello, world")
        diag.DIAG_vRecordPacket({"id": 1, "time": "t", "radio": "mesh", "direction": "rx",
                                 "source": "0x1", "dest": "0xFFFF", "portnum": 2, "size": 14,
                                 "raw_hex": "7ea5", "decoded": {}, "result": "ok"})
        self.assertIn("hello, world", diag.export_text("events"))
        row = json.loads(diag.export_jsonl("packets").splitlines()[0])
        self.assertEqual(sorted(row), ["decoded", "dest", "direction", "id", "portnum", "radio",
                                       "raw_hex", "result", "size", "source", "time"])
        csv = diag.export_csv("packets").splitlines()
        self.assertEqual(csv[0], "id,time,radio,direction,source,dest,portnum,size,result,raw_hex")
        self.assertIn('"hello, world"', diag.export_csv("events"))

    def test_export_zip_has_one_csv_per_kind(self):
        diag.DIAG_vLog("zip line")
        with zipfile.ZipFile(io.BytesIO(diag.export_zip())) as archive:
            self.assertEqual(sorted(archive.namelist()),
                             ["events.csv", "packets.csv", "sensor.csv", "vibration.csv"])
            self.assertIn("zip line", archive.read("events.csv").decode())

    def test_redaction_never_returns_a_secret(self):
        secret = "proximity-warning-dev-key"
        line = diag.redact("MESH_HMAC_KEY=%s" % secret, [secret])
        self.assertNotIn(secret, line)
        self.assertIn("[redacted]", line)

    def test_token_env_name_is_the_documented_one(self):
        self.assertEqual(diag.DIAG_TOKEN_ENV, "DASHBOARD_TOKEN")


if __name__ == "__main__":
    unittest.main()
