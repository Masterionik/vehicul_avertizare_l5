import time
import unittest
from collections import deque
from unittest.mock import Mock

from sdc.radio_pair import rf_test, host_bridge, compatibility


class PairTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = Mock(simulated=False), Mock(simulated=False)
        for i, link in enumerate((self.a, self.b)):
            link.host_inbox = deque()
            link.info.return_value = {"device": dict(node="!0000000%d" % (i+1), region="TEST",
                preset="LONG_FAST", channels=["primary"], use_preset=True)}

    def test_bridge_has_no_rf_or_injected_rx(self):
        self.assertEqual(host_bridge(self.a, self.b), self.b.host_inbox.pop())
        self.a.transmit_test.assert_not_called()
        self.b.poll.assert_not_called()

    def test_unknown_and_mismatched_configuration_block(self):
        a, b = [link.info()["device"] for link in (self.a, self.b)]
        self.assertEqual(compatibility(a, b), "UNKNOWN")
        b["channels"] = ["other"]
        self.assertEqual(rf_test(self.a, self.b, "TEST")["status"], "BLOCKED")
        self.a.transmit_test.assert_not_called()

    def test_local_send_is_insufficient(self):
        self.a.transmit_test.return_value = (14, 123)
        self.b.poll.return_value = []
        self.assertFalse(rf_test(self.a, self.b, "TEST", timeout=0)["peer_rx"])

    def test_independent_callback_correlation(self):
        for text in (None, "hello"):
            def send(dest, raw, is_text):
                self.b.poll.return_value = [dict(id=123, payload=raw.hex(), via_mqtt=False,
                    to=dest, portnum=1 if is_text else 256, monotonic=time.monotonic(),
                    ts="fixture", rssi=None, snr=None, **{"from": "!00000001"})]
                return len(raw), 123
            self.a.transmit_test.side_effect = send
            self.assertTrue(rf_test(self.a, self.b, "TEST", text, 0.2)["peer_rx"])

    def test_mqtt_and_wrong_packet_cannot_confirm_delivery(self):
        def send(dest, raw, is_text):
            event = dict(id=14, payload=raw.hex(), via_mqtt=True, to=dest, portnum=1,
                         monotonic=time.monotonic(), **{"from": "!00000001"})
            self.b.poll.return_value = [event, dict(event, id=15, via_mqtt=False)]
            return len(raw), 14
        self.a.transmit_test.side_effect = send
        result = rf_test(self.a, self.b, "TEST", "hello", 0.05)
        self.assertEqual(result["reason"], "TIMEOUT")
        self.assertFalse(result["peer_rx"])
        self.a.transmit_test.assert_called_once()
