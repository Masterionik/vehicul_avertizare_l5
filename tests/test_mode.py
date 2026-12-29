"""D4: runtime mode switch (mcd.config override, app/node, /api/mode/)."""

import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from app import node
from mcd import config, pcs
from rte import RTE_tModeState, RTE_vSetMode
from web import api


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.saved_mode = os.environ.get(config.SIM_ENV)
        os.environ[config.SIM_ENV] = "1"
        RTE_vSetMode(None)
        node.ALR_vShutdown()
        # The runtime is started by tests/test_web.py, so the switch restarts it here. A Django
        # request runs in another thread: the switch must not be called while one is in progress.
        self._was_running = node.NODE_bIsRunning()
        if self._was_running:
            node.NODE_vStop()

    def tearDown(self):
        RTE_vSetMode(None)
        if self.saved_mode is None:
            os.environ.pop(config.SIM_ENV, None)
        else:
            os.environ[config.SIM_ENV] = self.saved_mode
        if self._was_running:
            node.NODE_vStart()

    def test_override_beats_environment(self):
        RTE_vSetMode("sim")
        self.assertEqual(config.simulation_mode(), "sim")
        self.assertEqual(config.mode_source(), "runtime")
        self.assertTrue(config.use_simulation(True))       # forced sim even with real hardware
        RTE_vSetMode(None)
        os.environ[config.SIM_ENV] = "0"
        self.assertEqual(config.mode_source(), "env")
        self.assertFalse(config.use_simulation(True))      # hardware mode, hardware present

    def test_invalid_mode_is_ignored(self):
        RTE_vSetMode("sim")
        RTE_vSetMode("nonsense")
        self.assertEqual(config.simulation_mode(), "sim")

    def test_switch_needs_confirm(self):
        result = node.NODE_tSwitchMode("sim")
        self.assertFalse(result["ok"])
        self.assertIn("confirm", result["error"])

    def test_switch_refused_while_alert_active(self):
        original = node.NODE_bAlertActive
        node.NODE_bAlertActive = lambda: True
        try:
            result = node.NODE_tSwitchMode("hw", confirm=True)
            self.assertFalse(result["ok"])
            self.assertIn("alert", result["error"])
        finally:
            node.NODE_bAlertActive = original

    def test_switch_refused_while_runtime_running(self):
        """The switch needs a stopped runtime: the caller stops it first (see web/api.py)."""
        node.NODE_vStart()
        result = node.NODE_tSwitchMode("sim", confirm=True)
        self.assertFalse(result["ok"])
        self.assertIn("runtime must be stopped", result["error"])

    def test_switch_to_sim_reports_subsystems(self):
        result = node.NODE_tSwitchMode("sim", confirm=True)
        self.assertTrue(result["ok"])
        self.assertEqual(result["mode"], "sim")
        self.assertEqual(result["subsystems"]["sensors"]["state"], "simulated")
        for key in ("meshtastic", "zigbee"):
            self.assertIn(result["subsystems"][key]["state"], ("real", "simulated", "offline"))

    @patch.dict(os.environ, MCD_GPIO_ENABLED="1")
    @patch("rte.ZigbeeLink")
    @patch("rte.MeshtasticLink")
    def test_hardware_mode_does_not_fall_back_silently(self, mesh, zigbee):
        # Exercise real flock semantics independently of a running bench server.
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        lease = patch("ioc.RUNTIME_RESOURCE", root.name + "/runtime")
        lease.start()
        self.addCleanup(lease.stop)
        for failure in ("library", "chip", "open", None):
            gpio = None if failure == "library" else Mock()
            chips = [] if failure == "chip" else ["/dev/gpiochip0"]
            if failure in ("chip", "open"):
                gpio.gpiochip_open.side_effect = OSError("unavailable")
            with self.subTest(failure=failure), patch.object(pcs, "lgpio", gpio), \
                    patch.object(pcs.glob, "glob", return_value=chips):
                node.NODE_vStop()
                try:
                    result = node.NODE_tSwitchMode("hw", confirm=True)
                    sensors = result["subsystems"]["sensors"]
                    if failure:
                        self.assertFalse(result["ok"])
                        self.assertTrue(result["error"])
                        self.assertTrue(result["rolled_back"])
                        self.assertEqual(sensors["state"], "simulated")
                        self.assertEqual(config.mode_source(), "env")
                    else:
                        self.assertTrue(result["ok"])
                        gpio.gpiochip_open.assert_called()
                        self.assertEqual(sensors["state"], "real")
                finally:
                    node.NODE_vStop()
                    RTE_vSetMode(None)


class ModeApiTests(unittest.TestCase):
    """The Django-independent part of web.api (the view itself is covered by tests/test_web.py)."""

    def test_get_mode(self):
        status, payload = api.mode_state()
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertIn("subsystems", payload)
        self.assertIn("mode", payload)

    def test_post_mode_needs_confirm(self):
        status, payload = api.set_mode("sim", False)
        self.assertEqual(status, 409)
        self.assertIn("confirm", payload["error"])

    def test_post_mode_switch(self):
        status, payload = api.set_mode("sim", True)
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        # The API stops the runtime first, so the mode is applied as asked and the thread restarts.
        self.assertEqual(payload["mode"], "sim")
        self.assertTrue(node.NODE_bIsRunning())

    def test_post_mode_invalid_value(self):
        status, payload = api.set_mode("nonsense", True)
        self.assertEqual(status, 409)
        self.assertIn("mode must be", payload["error"])
