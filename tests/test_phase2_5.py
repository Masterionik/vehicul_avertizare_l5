"""Scenario boundaries on a running SIMULATED node."""
import os
import time
from unittest.mock import Mock, patch

from django.test import Client, SimpleTestCase, override_settings

from app import demo, node
from rte import sim_support
from sim import vehicles
from web import api, exports


@override_settings(ALLOWED_HOSTS=["testserver"])
class ScenarioTests(SimpleTestCase):
    path = "/api/sim/reset/"

    def setUp(self):
        env = patch.dict(os.environ, MCD_SIMULATE="1", MCD_HW_TESTS="0", MCD_GPIO_ENABLED="0",
                         MCD_RADIO_SIMULATE="1", DASHBOARD_TOKEN="")
        env.start()
        self.addCleanup(env.stop)
        node.NODE_vStop()
        node.NODE_vStart()
        self.addCleanup(node.NODE_vStop)

    def wait_state(self, **expected):
        end = time.monotonic() + 2
        while time.monotonic() < end:
            state = api.state()
            if all(state[k] == v for k, v in expected.items()):
                return state
            time.sleep(.02)
        self.fail(f"Missing state {expected}")

    def test_reset_stops_generator_without_restarting_worker(self):
        runtime = node.NODE_tRuntime()
        self.assertEqual(api.demo_start()[0], 202)
        self.wait_state(distance_cm=120)
        self.assertEqual(self.client.post(self.path).status_code, 200)
        self.assertIs(runtime, node.NODE_tRuntime())
        self.assertNotIn("demo", runtime.jobs)
        self.assertEqual(demo.status(), dict(running=False, steps=[], summary="", started_at=None))
        self.wait_state(distance_cm=300, level=0, impact=0, led=0, buzzer=0)
        self.assertEqual(api.demo_start()[0], 202)
        self.assertEqual(api.demo_stop()[0], 200)

    def test_reset_keeps_evidence_and_replay_guard(self):
        mesh, zigbee = sim_support.SIM_tGetLinks()
        self.assertEqual(api.sim_remote_alert("V2", "danger")[0], 200)
        self.assertEqual(api.sim_vibration(6)[0], 200)
        self.wait_state(remote_level=3, impact=1)
        raw = vehicles.get_vehicle("V2")._mesh.transport.sent_packets[-1]
        packet = exports.packets_query({"limit": 1})[1]["rows"][0]["id"]
        event = exports.logs_query({"limit": 1})[1]["rows"][0]["id"]

        def queue_and_reset():
            api.sim_remote_alert("V3", "warning", "zigbee")
            api.sim_vibration(6)
            return api.sim_reset()

        self.assertEqual(node.execute(queue_and_reset)[0], 200)
        state = self.wait_state(distance_cm=300, impact=0, remote_level=0, last_remote_alert=None,
                                led=0, buzzer=0, remote_alerts=[])
        self.assertEqual(state["vibration_edges_total"], 6)
        self.assertIn(packet, [r["id"] for r in exports.packets_query({})[1]["rows"]])
        self.assertIn(event, [r["id"] for r in exports.logs_query({})[1]["rows"]])
        self.assertEqual(sim_support.SIM_tGetLinks(), (mesh, zigbee))
        before = mesh.stats()["rx_replay"]
        mesh.transport.inject_rx(raw)
        node.execute(mesh.recv_alert)
        self.assertEqual(mesh.stats()["rx_replay"], before + 1)
        self.assertEqual(api.sim_remote_alert("V2", "warning")[0], 200)
        self.wait_state(remote_level=2)

    def test_no_mutation_for_mixed_or_disabled_sources(self):
        api.sim_distance(80)
        self.wait_state(distance_cm=80)
        mesh, zigbee = sim_support.SIM_tGetLinks()
        physical = Mock(simulated=False)
        for guard in (patch.object(sim_support, "SIM_bSensorsSimulated", return_value=False),
                      patch.object(sim_support, "gpio_disabled", return_value=True),
                      patch.object(sim_support, "SIM_tGetLinks", return_value=(physical, zigbee)),
                      patch.object(sim_support, "SIM_tGetLinks", return_value=(mesh, physical)),
                      patch.object(sim_support, "SIM_tGetLinks", return_value=(mesh, None)),
                      patch.object(sim_support, "SIM_tGetLinks", return_value=(None, zigbee))):
            with guard, patch.object(sim_support, "SIM_bSetDistanceCm") as setter:
                self.assertEqual(api.sim_reset()[0], 409)
                setter.assert_not_called()
        physical.recv_alert.assert_not_called()
        self.wait_state(distance_cm=80)

    def test_refuses_unrelated_job_and_non_owner(self):
        self.assertFalse(node.reset_scenario())

        def attempt():
            self.assertIsNone(node.NODE_bRequestJob("mesh_loopback"))
            return api.sim_reset()

        self.assertEqual(node.execute(attempt)[0], 409)

    def test_post_csrf_auth_and_stopped_worker(self):
        self.assertEqual(self.client.get(self.path).status_code, 405)
        self.assertEqual(Client(enforce_csrf_checks=True).post(self.path).status_code, 403)
        with patch.dict(os.environ, DASHBOARD_TOKEN="temporary"):
            self.assertEqual(self.client.post(self.path).status_code, 401)
        node.NODE_vStop()
        self.assertEqual(self.client.post(self.path).status_code, 503)

    def test_hybrid_local_reset_preserves_radio_and_blocks_automatic_tx(self):
        node.NODE_vStop()
        self.enterContext(patch.dict(os.environ, MCD_SIMULATE="0", MCD_GPIO_ENABLED="sim",
                                     MCD_RADIO_SIMULATE="0"))
        self.enterContext(patch("rte.acquire_runtime"))
        mesh = self.enterContext(patch("rte.MeshtasticLink")).return_value
        zigbee = self.enterContext(patch("rte.ZigbeeLink")).return_value
        for link in (mesh, zigbee, mesh.peer):
            link.simulated = False
            link.info.return_value = dict(simulated=False, connected=True)
            link.recv_alert.return_value = None
        node.NODE_vStart()
        self.addCleanup(node.NODE_vStop)
        self.assertEqual(api.state()["output_source"], "SIMULATED")
        self.assertEqual(api.sim_remote_alert("V2", "danger")[0], 409)
        self.assertEqual(api.sim_distance(20)[0], 200)
        self.wait_state(level=3)
        self.assertEqual(api.sim_vibration(6)[0], 200)
        self.wait_state(impact=1)
        alert = dict(node=42, level=2, distance_cm=60, kind=1, seq=1)
        mesh.recv_alert.side_effect = [alert] + [None] * 100
        self.wait_state(remote_level=2)
        response = self.client.post(self.path, {"scope": "local"})
        self.assertEqual(response.status_code, 200)
        state = self.wait_state(distance_cm=300, level=0, impact=0, remote_level=2)
        self.assertEqual(state["last_remote_alert"]["node"], 42)
        for link in (mesh, zigbee, mesh.peer):
            link.send_alert.assert_not_called()
            link.send_text.assert_not_called()
            link.transport.inject_rx.assert_not_called()
            link.disconnect.assert_not_called()
        self.assertEqual(sim_support.SIM_tGetLinks(), (mesh, zigbee))

    def test_local_reset_requires_simulated_gpio(self):
        for flag, value in (("gpio_disabled", True), ("SIM_bSensorsSimulated", False)):
            with patch.object(sim_support, flag, return_value=value), \
                    patch.object(sim_support, "SIM_bSetDistanceCm") as setter:
                self.assertEqual(self.client.post(self.path, {"scope": "local"}).status_code, 409)
                setter.assert_not_called()
