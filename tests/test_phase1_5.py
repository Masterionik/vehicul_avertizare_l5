"""Phase 1.5 integration with fake clocks, simulated GPIO and disconnected radios."""
import os
import unittest
from unittest.mock import Mock, call, patch

import ioc
import rte
from app import alr, imp, jobs, node, prx
from mcd import config, pcs, ultrasonic as us
from sdc.zigbee_link import ZigbeeLink
from web import api


class ReadinessTests(unittest.TestCase):
    def test_conflict_before_chip_open(self):
        with patch.object(config, "GPIO_US_ECHO", config.GPIO_LED), \
                patch.object(pcs, "_initialized", False), patch.object(pcs, "_open_chip") as chip:
            with self.assertRaisesRegex(ValueError, "duplicate"):
                pcs.PCS_vInit()
            chip.assert_not_called()

    @patch.dict(os.environ, MCD_VIB2="0")
    def test_absent_vibration_pin_is_never_claimed_by_snapshot(self):
        with patch.object(pcs, "PCS_u8GetGpio", return_value=0) as read:
            self.assertNotIn("VIB2", ioc.IOC_tPinLevels())
            self.assertNotIn(call(25), read.call_args_list)
        rows = {r["signal_name"]: r for r in ioc.pin_table()}
        self.assertFalse(rows["VIB2"]["enabled"])
        for name, bcm, header in (("LED", 20, 38), ("GREEN_LED", 21, 40), ("BUZZER", 18, 12)):
            self.assertEqual((rows[name]["bcm"], rows[name]["header"]), (bcm, header))

    def test_falling_edge_and_timeout_units(self):
        backend = Mock(RISING_EDGE=1, FALLING_EDGE=2)
        backend.gpio_wait_for_edge.side_effect = [(1, 1000), (0, 5801000)]
        with patch.object(pcs, "lgpio", backend), patch.object(pcs, "_handle", 7), \
                patch.dict(us._io, write=Mock(), read=lambda pin: 0, edge=None):
            self.assertEqual(us._measure_echo_us(), (5800, us.US_READ_VALID))
        self.assertEqual(backend.gpio_wait_for_edge.call_args_list[-1].args, (7, 24, 2, 30000))

    def test_fault_interrupts_confirmation(self):
        p = prx.PRX()
        p.update(20, 0)
        p.update(20, 100)
        p.update(rte.RTE_DISTANCE_INVALID, 200, rte.RTE_READ_FAULT)
        self.assertEqual(p.update(20, 300), 0)
        p.update(20, 400)
        self.assertEqual(p.update(20, 500), 3)

    @patch.dict(os.environ, AVS_IMPACT_MIN_EDGES="4")
    def test_configurable_edge_threshold(self):
        detector = imp.IMP()
        self.assertFalse(detector.update(3, 0))
        self.assertTrue(detector.update(1, 300))

    def test_impact_flash_overrides_danger_and_remote(self):
        manager = alr.AlertManager()
        manager.on_remote(0, dict(node=1, kind=1, level=2, distance_cm=40), "mesh")
        manager.update(0, 3, 1, 10)
        self.assertEqual(manager.update(100, 3, 1, 10)["led"], 0)

    def test_expired_remote_alert_beeps_again(self):
        manager = alr.AlertManager()
        for t in (0, 2500):
            manager.on_remote(t, dict(node=1, kind=1, level=2, distance_cm=40), "zigbee")
            self.assertEqual(manager.update(t, 0, 0, 300)["buzzer"], 1)

    def test_both_shutdown_writes_attempted(self):
        with patch.object(alr, "RTE_vSetBuzzer", side_effect=OSError), patch.object(alr, "RTE_vSetLed") as led:
            with self.assertRaises(OSError):
                alr.ALR_vShutdown()
            led.assert_called_once_with(0)

    def test_real_zigbee_send_blocked(self):
        link = ZigbeeLink(simulated=False)
        link.transport = Mock()
        link.transport.send_packet.return_value = 4
        self.assertEqual(link._send_wire(b"test"), 0)
        link.transport.send_packet.assert_not_called()


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        running = node.NODE_bIsRunning()
        node.NODE_vStop()
        if running:
            self.addCleanup(node.NODE_vStart)
        self.addCleanup(node.NODE_vStop)
        rte.RTE_vInit()
        node._runtime = node.NodeRuntime()

    def test_fresh_stale_missing_recovered(self):
        with patch.object(node, "_now_ms", return_value=100) as clock:
            node.NODE_vStep()
            self.assertEqual(api.state()["sensor_status"], "VALID")
            clock.return_value += prx.PRX_STALE_MS
            state = api.state()
            self.assertIsNone(state["distance_cm"])
            self.assertEqual(state["sensor_status"], "STALE")
            us.US_vSimSetDistanceCm(None)
            node.NODE_vStep()
            self.assertEqual(api.state()["sensor_status"], "NO_TARGET")
            us.US_vSimSetDistanceCm(50)
            node.NODE_vStep()
            self.assertEqual(api.state()["distance_cm"], 50)
            self.assertEqual(api.state()["sample_age_ms"], 0)

    def test_job_does_not_consume_impact(self):
        with patch.object(jobs, "SIM_bSensorsSimulated", return_value=False):
            self.assertIsNone(node.NODE_bRequestJob("vibration_watch"))
        node.NODE_vStep(0)
        ioc.IOC_vSimInjectVibrationEdges(3)
        node.NODE_vStep(100)
        self.assertEqual(api.state()["impact"], 1)

    def test_off_cancels_pending_job_and_updates_snapshot(self):
        with patch.object(jobs, "SIM_bSensorsSimulated", return_value=False):
            self.assertIsNone(node.NODE_bRequestJob("buzzer_vibration"))
        node.NODE_vClearPulses()
        node.NODE_vStep(100)
        self.assertEqual(api.state()["buzzer"], 0)
        self.assertTrue(node.NODE_bRequestPulse("led", 500, 100))
        node.NODE_vStep(200)
        node.NODE_vClearPulses()
        self.assertEqual(api.state()["led"], 0)

    def test_simulated_remote_cannot_actuate_real_gpio(self):
        with patch("rte.sim_support.IOC_bIsSimulated", return_value=False), \
                patch.object(alr, "RTE_tGetMeshAlert", side_effect=[
                    dict(node=1, kind=1, level=2, distance_cm=40), None]):
            node.NODE_vStep(0)
            self.assertEqual(api.state()["buzzer"], 0)

    def test_simulated_history_keeps_source(self):
        import diag
        node.NODE_vStep(0)
        node.NODE_vStep(1000)
        for row in (diag.DIAG_lSensor(1)[0], diag.DIAG_lVibration(1)[0]):
            self.assertEqual(row["source"], "SIMULATED")

    def test_stale_gap_restarts_confirmation(self):
        us.US_vSimSetDistanceCm(20)
        for t in (0, 100, 1000):
            node.NODE_vStep(t)
        self.assertEqual(node.NODE_tGetStatus()["level"], 0)


class OverridesTests(unittest.TestCase):
    @patch.dict(os.environ, MCD_SIMULATE="0", MCD_GPIO_ENABLED="sim")
    def test_simulated_gpio_override_without_enabling_outputs(self):
        with patch.object(config, "_mode_override", None):
            self.assertFalse(config.gpio_disabled())
            self.assertEqual(ioc.IOC_tModeState()["subsystems"]["sensors"]["state"], "simulated")

    @patch.dict(os.environ, MCD_SIMULATE="0", MCD_RADIO_SIMULATE="1")
    def test_radio_simulation_independent_of_gpio(self):
        with patch.object(config, "_mode_override", None):
            self.assertTrue(ZigbeeLink().simulated)
            self.assertTrue(rte.MeshtasticLink(modem=True).simulated)
            self.assertFalse(config.forces_simulation())
