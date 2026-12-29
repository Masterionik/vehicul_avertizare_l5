"""Owner-thread controls with mocked radios only."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch, Mock

from sim import supervision as gate, radio_lab
from sdc import pair_monitor as monitor


class SessionTests(TestCase):
    def setUp(self):
        self.links = [SimpleNamespace(expected=node, info=lambda: {"traffic": {"last_connection": 1}})
                      for node in monitor.IDS.values()]
        self.request = dict(source="A", dest="B", kind="WARNING", mode="RF", confirm=True, broadcast=True)
        self.addCleanup(gate.close)
        self.addCleanup(monitor.clear)
        self.check = self.enterContext(patch.object(gate, "approved_trial", return_value=Mock()))
        self.enterContext(patch.object(gate, "APPROVAL", Mock(exists=lambda: False)))
        self.assertEqual(gate.control(dict(action="open", confirmed=True, tx_dbm={"A":1,"B":1},
                                           observed_hz={"A":869525000,"B":869525000}), self.links)[0], 200)

    def test_missing_observations_and_failed_recheck(self):
        gate.close()
        self.assertEqual(gate.control(dict(action="open", confirmed=True), self.links)[0], 400)
        self.check.return_value = None
        self.assertEqual(gate.control(dict(action="open", confirmed=True, tx_dbm={"A":1,"B":1},
                                           observed_hz={"A":869525000,"B":869525000}), self.links)[0], 409)
        self.assertIsNone(gate.status(self.links))

    def test_limit_replay_and_confirmation(self):
        for _ in range(gate.MAX_TRIALS):
            p = dict(self.request, ticket=gate.status(self.links)["ticket"])
            self.assertIsNone(gate.consume(self.links, dict(p, confirm=False)))
            self.assertTrue(gate.consume(self.links, p))
            self.assertIsNone(gate.consume(self.links, p))
        self.assertIsNone(gate.status(self.links))

    def test_cancel(self):
        gate.control(dict(action="cancel"), self.links)
        self.assertIsNone(gate.status(self.links))

    def test_disconnect(self):
        self.assertIsNone(gate.status(self.links[:1]))
        self.assertIsNone(gate.status(self.links))

    def test_expiry(self):
        with patch.object(gate, "monotonic", return_value=float("inf")):
            self.assertIsNone(gate.status(self.links))

    def test_hybrid(self):
        p = dict(self.request, hybrid=True, cm=60, ticket=gate.status(self.links)["ticket"])
        sample = dict(sample_age_ms=10, running=True, output_source="SIMULATED", sensor_status="VALID",
                      mesh=dict(simulated=False), impact=False, level=2, distance_cm=60)
        for changes in (dict(level=0), dict(output_source="GPIO"), dict(sensor_status="STALE")):
            self.assertEqual(radio_lab.run(p, self.links, sample=dict(sample, **changes))[0], 409)
        self.check.return_value.transmit_test.return_value = (14, 123)
        status, tx = radio_lab.run(p, self.links, sample=sample)
        self.assertEqual(status, 202)
        self.assertEqual(tx["payload"]["distance_cm"], 60)
        self.assertEqual(tx["source"], monitor.IDS["A"])
        with patch.object(monitor, "monotonic", return_value=float("inf")):
            self.assertEqual(monitor.history()[0]["outcome"], "TIMEOUT")


class NetworkTests(TestCase):
    def setUp(self):
        from sim import network, vehicles
        self.network = network
        self.addCleanup(network.reset)
        self.addCleanup(vehicles.reset_vehicles)

    def test_positions(self):
        p = dict(vehicle="A", source="SIMULATED")
        self.network.configure(p)
        rows = self.network.snapshot()["vehicles"]
        self.assertEqual(len(set(row["node"] for row in rows.values())), 4)
        self.assertEqual(rows["A"]["radio"], "Physical")
        self.assertEqual(rows["A"]["source"], "SIMULATED")
        self.assertIsNone(rows["B"]["point"])
        manual = dict(vehicle="B", source="MANUALLY CONFIGURED DEMO", lat=45, lon=25)
        self.assertEqual(self.network.configure(dict(manual, lat=91))[0], 400)
        self.network.configure(manual)
        self.assertEqual(self.network.snapshot()["vehicles"]["B"]["point"], [45, 25])
        self.assertEqual(self.network.configure(dict(p, available=False))[0], 400)

    def test_loss(self):
        from sim import vehicles
        self.network.configure(dict(vehicle="V2", available=False))
        self.assertFalse(vehicles.send_scripted_alert("V2", "danger")["ok"])
        self.assertTrue(vehicles.get_vehicle("V3").available)

    def test_local_gate(self):
        from django.test import RequestFactory
        from web.views import api_radio_lab
        r = RequestFactory().post("/api/radio-lab/", {"action": "open"}, content_type="application/json")
        with patch.dict("os.environ", DASHBOARD_TOKEN=""):
            self.assertEqual(api_radio_lab(r).status_code, 403)
        with patch.dict("os.environ", DASHBOARD_TOKEN="required"):
            self.assertEqual(api_radio_lab(r).status_code, 401)

    def test_instrument_state_is_opt_in(self):
        from web import api
        self.assertNotIn("hold_ms", api.state())
        self.assertEqual(api.state(instruments=True)["hold_ms"]["mesh"], 12500)

    def test_launcher_blocks_physical_without_acceptance(self):
        import subprocess
        r = subprocess.run(["scripts/start-avs.sh", "physical"], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=3)
        self.assertEqual(r.returncode, 1)
        self.assertIn(b"Blocked", r.stderr)


class RemoteTests(TestCase):
    def test_only_same_simulated_source_can_clear(self):
        from app.alr import AlertManager
        manager = AlertManager()
        alert = dict(node=1, kind=1, level=3, distance_cm=20, simulated=True)
        manager.on_remote(100, alert, "mesh")
        manager.on_remote(200, dict(alert, level=0, node=2), "mesh")
        self.assertEqual(manager.remote_level(200), 3)
        manager.on_remote(300, dict(alert, level=0), "mesh")
        self.assertEqual(manager.remote_level(300), 0)


class IntegrationTests(TestCase):
    def test_custom_range_reaches_simulated_rte(self):
        from app import node
        from web import views
        from sim import network
        from time import monotonic, sleep
        with patch.dict("os.environ", MCD_SIMULATE="1", MCD_RADIO_SIMULATE="1", MCD_HW_TESTS="0"):
            node.NODE_vStart()
            try:
                p = dict(vehicle="V2", script="warning", radio="mesh")
                self.assertEqual(views._custom_peer(dict(p, cm=300))[0], 400)
                self.assertEqual(views._custom_peer(dict(p, cm=55))[0], 200)
                end = monotonic() + 2
                while monotonic() < end and not node.NODE_tGetStatus()["last_remote_alert"]:
                    sleep(.05)
                self.assertEqual(node.NODE_tGetStatus()["last_remote_alert"]["distance_cm"], 55)
                self.assertEqual(views._reset_demo()[0], 200)
                self.assertIsNone(node.execute(network.snapshot)["vehicles"]["V2"]["last"])
            finally:
                node.NODE_vStop()
            self.assertFalse(node.NODE_bIsRunning())

    def test_hybrid_receiver_event_provenance(self):
        from app.node import NodeRuntime
        from web.timeline import collect
        runtime = NodeRuntime()
        runtime.log("remote alert via mesh: node 0x62f9fd48 kind 1 level 2", physical_rx=True)
        rows = collect(dict(ids=monitor.IDS, nodes={}, history=[]), runtime.events)
        remote = next(r for r in rows if r["kind"] == "Remote")
        self.assertEqual((remote["vehicle"], remote["source"], remote["level"]), ("A","Physical","2"))
