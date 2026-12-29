import unittest
from unittest.mock import patch

from django.test import Client
from sim import radio_lab as lab


class LabTests(unittest.TestCase):
    def tearDown(self):
        lab.clear()

    def request(self, **kwargs):
        return lab.run(dict({"source": "A", "dest": "B", "mode": "SIMULATED",
                             "kind": "TEXT", "text": "test"}, **kwargs))

    def test_denials(self):
        for args in (dict(dest="A"), dict(source=[]), dict(kind="ROAD"),
                     dict(text=" "), dict(text="ü"*101), dict(mode="auto")):
            self.assertEqual(self.request(**args)[0], 400)
        for kind in ("TEXT", "CLEAR", "IMPACT"):
            self.assertEqual(self.request(kind=kind, mode="RF")[0], 409)
        self.assertEqual(lab.history(), [])

    @patch("sdc.meshtastic_link.MeshtasticLink.transmit_test")
    def test_isolation_and_shutdown(self, send):
        for src, dst, kind in (("A","B","TEXT"), ("B","A","CLEAR"), ("A","B","IMPACT")):
            status, row = self.request(source=src, dest=dst, kind=kind)
            self.assertEqual(status, 200)
            self.assertEqual((row["source"], row["dest"], row["provenance"]), (src,dst,"SIMULATED"))
            self.assertEqual(row["signature"], None if kind == "TEXT" else "VALID")
            self.assertIsNone(row["packet_id"])
            self.assertEqual(row["direction"], "RX")
            self.assertEqual(lab.history()[1]["test_id"], row["test_id"])
        send.assert_not_called()
        lab.clear()
        self.assertFalse(lab.history())

    def test_failure_and_timeout(self):
        with patch("sdc.transport_sim.SimulatedTransport.inject_rx"):
            self.assertEqual(self.request()[1]["outcome"], "TIMEOUT")
        with patch("sdc.transport_sim.SimulatedTransport.send_packet", return_value=0):
            self.assertEqual(self.request()[1]["outcome"], "FAILED")

    def test_missing_and_incompatible(self):
        self.assertEqual(lab.inventory([])["compatibility"], "UNKNOWN")
        links = [dict(connected=True, owned=True, transport="serial", simulated=False,
                      device=dict(node=node, region="EU_868", preset="LONG_FAST", channels=[node]))
                 for node in lab.IDS.values()]
        self.assertEqual(lab.inventory(links)["compatibility"], "INCOMPATIBLE")
        links[0]["owned"] = False
        self.assertEqual(lab.inventory(links)["compatibility"], "UNKNOWN")

    def test_csrf(self):
        response = Client(enforce_csrf_checks=True).post("/api/radio-lab/", {})
        self.assertEqual(response.status_code, 403)

    def test_passive_observation_excludes_foreign_sessions(self):
        from sdc.pair_monitor import observe
        event = {"from": lab.IDS["A"], "to": lab.IDS["B"], "id": 41, "via_mqtt": True,
                 "portnum": 1, "text": "test", "rssi": None, "snr": 0, "ts": "fixture"}
        observe(event, lab.IDS["A"], 1)
        self.assertFalse(lab.history())
        observe(event, lab.IDS["B"], 1)
        row, = lab.history()
        self.assertEqual((row["provenance"], row["outcome"], row["snr"]), ("MQTT", "UNVERIFIED", 0))

    def test_token_and_runtime_shutdown(self):
        from app import node
        with patch.dict("os.environ", DASHBOARD_TOKEN="fixture", MCD_SIMULATE="1"):
            client = Client()
            path = "/api/radio-lab/"
            self.assertEqual(client.post(path, {}).status_code, 401)
            node.NODE_vStart()
            try:
                params = dict(source="A", dest="B", kind="CLEAR", mode="SIMULATED")
                response = client.post(path, params, HTTP_X_DASHBOARD_TOKEN="fixture")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(client.get(path).json()["history"][0]["signature"], "VALID")
            finally:
                node.NODE_vStop()
            self.assertFalse(lab.history())

    def test_one_shot_pair_callback(self):
        from sdc import pair_monitor as monitor
        from unittest.mock import Mock
        import time
        link = Mock()
        link.transmit_test.return_value = (5, 42)
        tx = monitor.start(link, "A", "B", "TEXT", "hello")
        self.assertEqual(tx["outcome"], "SUBMITTED")
        event = dict(id=42, payload="hello".encode().hex(), via_mqtt=False, text="hello",
                     to=lab.IDS["B"], portnum=1, monotonic=time.monotonic(), ts="fixture",
                     rssi=-75, snr=0, **{"from":lab.IDS["A"]})
        for change in (dict(id=41), dict(payload="00"), dict(via_mqtt=True), dict(monotonic=0)):
            monitor.observe(dict(event, **change), lab.IDS["B"], 1)
            self.assertEqual(lab.history()[0]["outcome"], "UNVERIFIED")
        monitor.observe(event, lab.IDS["B"], 1)
        rx = lab.history()[0]
        self.assertEqual((rx["outcome"], rx["test_id"], rx["snr"]), ("RF VERIFIED", tx["test_id"], 0))
        self.assertGreaterEqual(rx["latency_ms"], 0)
        link.transmit_test.assert_called_once()

    def test_signed_timeout_without_retry(self):
        from sdc import pair_monitor as monitor
        from unittest.mock import Mock
        link = Mock()
        link.transmit_test.return_value = (14, 11)
        with patch("sdc.pair_monitor.monotonic", return_value=0):
            monitor.start(link, "B", "A", "CLEAR", "")
        self.assertEqual(lab.history()[0]["outcome"], "TIMEOUT")
        link.transmit_test.assert_called_once()

    def test_operator_release_checks_live_pair_and_is_consumed_once(self):
        import json
        import os
        from pathlib import Path
        import tempfile
        import time
        from unittest.mock import Mock
        from sdc import radio_pair as pair
        from sdc.meshtastic_link import MeshtasticLink

        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,
                MCD_GPIO_ENABLED="0", MCD_SIMULATE="0", MESH_HMAC_KEY="fixture", DASHBOARD_TOKEN="fixture"):
            directory = Path(root)
            approval = directory / "approved.json"
            key = os.urandom(32)
            (directory / "AVS_TEST.psk").write_bytes(key)
            release = dict(source="B", kind="CLEAR", issued=time.time(), tx_dbm={"A":1,"B":1},
                           hardware_erp_airtime_approved=True, observed_hz={"A":869525000, "B":869525000})
            approval.write_text(json.dumps(release))
            links = []
            for label, identity in lab.IDS.items():
                link = Mock(spec=MeshtasticLink)
                link.port = directory / label
                link.port.touch()
                link.simulated = False
                link.info.return_value = dict(connected=True, owned=True, usb_present=True, transport="serial",
                    device=dict(node=identity, region="EU_868", preset="LONG_FAST", use_preset=True,
                                slot=0, offset=0, frequency=0, duty_override=False,
                                channels=[dict(index=0, role="PRIMARY", name="AVS_TEST")]))
                local = Mock()
                link._iface = Mock(localNode=local)
                local.localConfig.lora = Mock(tx_power=1, tx_enabled=True, ignore_mqtt=True, config_ok_to_mqtt=False)
                local.moduleConfig.mqtt.enabled = False
                local.channels = [Mock(settings=Mock(psk=key, uplink_enabled=False, downlink_enabled=False))]
                links.append(link)
            params = dict(source="B", dest="A", mode="RF", kind="CLEAR")
            with patch.object(pair, "PRIVATE", directory), patch.object(pair, "APPROVAL", approval):
                local.moduleConfig.mqtt.enabled = True
                self.assertEqual(lab.run(params, links)[0], 409)
                local.moduleConfig.mqtt.enabled = False
                local.channels[0].settings.psk = b"wrong"
                self.assertEqual(lab.run(params, links)[0], 409)
                local.channels[0].settings.psk = key
                self.assertEqual(lab.run(dict(params, kind="TEXT", text="test"), links)[0], 409)
                local.localConfig.lora.tx_power = 27
                self.assertEqual(lab.run(params, links)[0], 409)
                local.localConfig.lora.tx_power = 1
                del release["observed_hz"]
                approval.write_text(json.dumps(release))
                self.assertEqual(lab.run(params, links)[0], 409)
                release["observed_hz"] = {"A":869525000, "B":869525000}
                approval.write_text(json.dumps(release))
                self.assertTrue(approval.exists())
                links[1].transmit_test.return_value = (14, 17)
                status, tx = lab.run(params, links)
                self.assertEqual(status, 202)
                links[0].transmit_test.assert_not_called()
                self.assertFalse(approval.exists())
                raw = links[1].transmit_test.call_args.args[1]
                from sdc.pair_monitor import observe
                observe(dict(id=17, payload=raw.hex(), via_mqtt=False, portnum=256,
                             to=lab.IDS["A"], monotonic=time.monotonic(), ts="fixture",
                             rssi=-66, snr=1, **{"from":lab.IDS["B"]}), lab.IDS["A"], 1)
                rx = lab.history()[0]
                self.assertEqual((rx["outcome"], rx["signature"], rx["test_id"]),
                                 ("RF VERIFIED", "VALID", tx["test_id"]))
                self.assertEqual(lab.run(params, links)[0], 409)
                links[1].transmit_test.assert_called_once()
