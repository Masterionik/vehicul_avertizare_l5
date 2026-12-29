import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import rte
from app import node
from mcd import config, ownership
from sdc import MeshtasticLink, ZigbeeLink
from web import api


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, MCD_SIMULATE="1")
        env.start()
        self.addCleanup(env.stop)
        node.NODE_vStop()
        rte.RTE_vSetMode(None)
        self.addCleanup(node.NODE_vStop)

    def test_alias_across_processes(self):
        with tempfile.TemporaryDirectory() as root:
            alias = root + "/by-id"
            os.symlink(root + "/tty", alias)
            with ownership.acquire(alias):
                with self.assertRaises(OSError):
                    ownership.acquire(root + "/tty")
                child = subprocess.run([sys.executable, "-c",
                    "from mcd.ownership import acquire; import sys; acquire(sys.argv[1])", alias],
                    capture_output=True)
                self.assertIn(b"resource busy", child.stderr)
            ownership.acquire(alias).close()
            with patch.dict(os.environ, MESHTASTIC_PORT=alias, ZIGBEE_PORT=root + "/tty"):
                for channel in config.usb_channels():
                    self.assertIn("conflict", config.serial_error(channel))

    def test_unidentified_zigbee_disabled(self):
        with patch.object(config, "detect_port", return_value=None), patch.dict(os.environ, ZIGBEE_PORT="", MCD_ZIGBEE_PORT=""):
            link = ZigbeeLink(simulated=False)
            with patch.object(link.transport, "open") as opening:
                self.assertFalse(link.connect())
                opening.assert_not_called()

    def test_timeout_cancel_and_concurrent_connect(self):
        link = MeshtasticLink(host="fixture", simulated=False)
        wait = threading.Event()
        iface = Mock()
        def delayed():
            wait.wait(1)
            return iface
        with patch.object(link, "_connect_blocking", side_effect=delayed) as opening:
            self.assertFalse(link.connect(timeout=0.01))
            self.assertFalse(link.connect())
            wait.set()
            link.disconnect()
            opening.assert_called_once()
            iface.close.assert_called_once()
            self.assertFalse(link.is_connected())

    def test_retry_backoff_duplicate_and_shutdown(self):
        link = MeshtasticLink(host="fixture", simulated=False)
        iface = Mock()
        with patch.object(link, "_connect_blocking", side_effect=[OSError(), iface]) as opening:
            self.assertFalse(link.connect())
            self.assertFalse(link.connect())
            self.assertEqual(opening.call_count, 1)
            link._retry_at = 0
            link.retry()
            link._worker.join(timeout=1)
            self.assertFalse(link._worker.is_alive())
            self.assertTrue(link.is_connected())
            self.assertTrue(link.connect())
            self.assertEqual(opening.call_count, 2)
            link.disconnect()
            iface.close.assert_called_once()

    def test_refusal_keeps_runtime_and_commands_run_on_owner(self):
        node.NODE_vStart()
        owner = node.execute(threading.current_thread)
        self.assertIsNot(owner, threading.current_thread())
        self.assertEqual(api.set_mode("bad", True)[0], 409)
        self.assertIs(node.execute(threading.current_thread), owner)
        node.NODE_vStop()
        self.assertFalse(owner.is_alive())
        node.NODE_vStart()
        self.assertIsNot(node.execute(threading.current_thread), owner)

    def test_mixed_sensor_cannot_transmit(self):
        real = Mock(simulated=False)
        with patch.object(rte, "_mesh", real):
            self.assertEqual(rte.RTE_u16SendMeshAlert(1, 3, 10), 0)
            real.send_alert.assert_not_called()

    def test_disconnect_while_opening_drops_completion(self):
        started, release = threading.Event(), threading.Event()
        iface = Mock()
        link = MeshtasticLink(host="fixture", simulated=False)

        def open_slowly():
            started.set()
            release.wait(2)
            return iface

        with patch.object(link, "_connect_blocking", side_effect=open_slowly):
            link.connect(background=True)
            self.assertTrue(started.wait(1))
            closer = threading.Thread(target=link.disconnect)
            closer.start()
            try:
                for _ in range(100):
                    if link._closing:
                        break
                    threading.Event().wait(0.005)
                self.assertTrue(link._closing)
                self.assertFalse(link.connect())
            finally:
                release.set()
                closer.join(2)
            self.assertFalse(closer.is_alive())
            self.assertFalse(link.is_connected())
            iface.close.assert_called_once()

    def test_busy_runtime_rolls_back_before_gpio_or_serial(self):
        with tempfile.TemporaryDirectory() as root, patch("ioc.RUNTIME_RESOURCE", root), \
                ownership.acquire(root), patch("rte.IOC_vInit", wraps=rte.IOC_vInit) as init:
            result = node.NODE_tSwitchMode("hw", True)
            self.assertFalse(result["ok"])
            self.assertIn("resource busy", result["error"])
            self.assertTrue(result["rolled_back"])
            self.assertTrue(config.forces_simulation())
            init.assert_called_once_with()  # simulation rollback only

    @patch("rte.ZigbeeLink.retry")
    @patch("rte.MeshtasticLink.retry")
    @patch("rte.ZigbeeLink.connect", return_value=False)
    @patch("rte.MeshtasticLink.connect", return_value=False)
    def test_radio_only_never_opens_gpio(self, mesh, zigbee, retry_mesh, retry_zigbee):
        # Exercise real flock semantics independently of a running bench server.
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        lease = patch("ioc.RUNTIME_RESOURCE", root.name + "/runtime")
        lease.start()
        self.addCleanup(lease.stop)
        with patch.dict(os.environ, MCD_GPIO_ENABLED="0"), patch("mcd.pcs._open_chip") as chip:
            try:
                result = node.transition("hw", True)
                self.assertTrue(result["ok"])
                self.assertEqual(api.mode_state()[1]["subsystems"]["sensors"]["status"], "DISABLED")
                node.execute(lambda: node.NODE_vStep(5000))
                self.assertIsNone(api.state()["distance_cm"])
                self.assertFalse(api.state()["simulation"]["sensors"])
                self.assertFalse(api.state()["sensor_fault"])
                self.assertEqual(api.pulse("led")[0], 409)
                self.assertEqual(api.sim_distance(50)[0], 403)
                chip.assert_not_called()
            finally:
                node.NODE_vStop()
                rte.RTE_vSetMode(None)

    def test_simultaneous_transitions_have_one_worker(self):
        from concurrent.futures import ThreadPoolExecutor
        node.NODE_vStart()
        with ThreadPoolExecutor(max_workers=3) as pool:
            outcomes = list(pool.map(lambda _: api.set_mode("sim", True)[0], range(3)))
        self.assertEqual(outcomes, [200] * 3)
        self.assertEqual(sum(t.name == "node-runtime" for t in threading.enumerate()), 1)
