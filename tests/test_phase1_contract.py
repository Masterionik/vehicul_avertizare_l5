import os
import unittest
from unittest.mock import patch

from django.test import Client
from app import node, jobs
from web import api


class PhaseOneContracts(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, MCD_SIMULATE="1", DASHBOARD_TOKEN="")
        env.start()
        self.addCleanup(env.stop)
        node.NODE_vStop()
        node.NODE_vStart()
        self.addCleanup(node.NODE_vStop)

    def test_production_loopbacks(self):
        runtime = node.NodeRuntime()
        for name in ("mesh_loopback", "zigbee_loopback"):
            gen = jobs.start(runtime, name)
            result = jobs.advance(gen, runtime, 12345)
            self.assertEqual(result["status"], "SIMULATED")
            self.assertTrue(result["data"]["correlated"])
        self.assertNotEqual(*[row["data"]["message_id"] for row in runtime.job_results.values()])

    def test_nonzero_deadlines(self):
        runtime = node.NodeRuntime()
        runtime.now_ms = 25000
        with patch.object(jobs, "SIM_bSensorsSimulated", return_value=False):
            for output in ("buzzer", "led"):
                jobs.start(runtime, output + "_pulse", {"duration_ms": 300})
                self.assertEqual(runtime.pulses[output], 25300)

    def test_rendered_pages_and_diagnostics(self):
        client = Client()
        for path, ids in (("/devices/", ["scan", "devices", "tcp-add"]), ("/radio/", ["mesh-test"]),
                          ("/hardware/", ["run-all", "run-mesh_loopback"])):
            html = client.get(path).content.decode()
            for item in ids:
                self.assertEqual(html.count('id="%s"' % item), 1)
        system = client.get("/api/system/").json()
        self.assertTrue(system["pins"]["rows"])
        self.assertEqual(system["mode"]["subsystems"]["sensors"]["status"], "SIMULATED")
        self.assertIn("vibration", client.get("/api/sensors/history/").json())
        self.assertEqual(client.post("/api/sim/vibration/", {"count": 3}).json()["edges"], 3)
        self.assertEqual(client.post("/api/mesh/test/", {"text": "ABC"}).json()["sent_bytes"], 3)
        row = api.tests_run("meshtastic")[1]["results"][0]
        self.assertEqual(row["outcome"], "SIMULATED")
        self.assertIn(row, api.tests_list()[1]["results"])

    def test_token_session(self):
        with patch.dict(os.environ, DASHBOARD_TOKEN="fixture"):
            client = Client()
            self.assertEqual(client.post("/api/access/token/").status_code, 401)
            self.assertEqual(client.post("/api/access/token/", HTTP_X_DASHBOARD_TOKEN="fixture").status_code, 200)
            self.assertEqual(client.get("/api/export/logs.txt/").status_code, 200)

    def test_dashboard_states(self):
        import shutil
        import subprocess
        from pathlib import Path
        if not shutil.which("node"):
            self.skipTest("Node.js unavailable")
        subprocess.run(["node", str(Path(__file__).with_name("test_phase1_state.js"))],
                       check=True, timeout=10)
