"""Two independent USB sessions. Inventory and host bridging never send on air."""
import argparse
from pathlib import Path
import json
import logging
import os
import time
import uuid
from contextlib import ExitStack
from datetime import datetime, timezone

from mcd import config
from .meshtastic_link import MeshtasticLink
from .pair_monitor import IDS, LEVELS, busy
from .packets import encode_alert, decode_alert


def enum_name(obj, key):
    if obj is None:
        return None
    field = obj.DESCRIPTOR.fields_by_name.get(key)
    if field and field.enum_type:
        value = field.enum_type.values_by_number.get(getattr(obj, key))
        return value.name if value else None


def metadata(iface):
    """Allowlist individual fields. Never serialize a channel or user object."""
    user = (iface.getMyNodeInfo() or {}).get("user") or {}
    local = iface.localNode
    lora = getattr(local.localConfig, "lora", None)
    channels = [{"index": c.index, "role": enum_name(c, "role"), "name": c.settings.name}
                for c in local.channels or [] if c.role]
    primary = next((c.settings for c in local.channels or [] if c.role == 1), None)
    mqtt = local.moduleConfig.mqtt if local.moduleConfig.HasField("mqtt") else None
    return {"tx_enabled": lora.tx_enabled, "tx_dbm": lora.tx_power,
            "device_role": enum_name(local.localConfig.device, "role"),
            "rebroadcast": enum_name(local.localConfig.device, "rebroadcast_mode"),
            "config_ok_to_mqtt": lora.config_ok_to_mqtt,
            "ignore_mqtt": lora.ignore_mqtt, "mqtt": getattr(mqtt, "enabled", None),
            "uplink": getattr(primary, "uplink_enabled", None),
            "downlink": getattr(primary, "downlink_enabled", None),
            "node": user.get("id"), "short": user.get("shortName"), "long": user.get("longName"),
            "model": user.get("hwModel"), "firmware": getattr(iface.metadata, "firmware_version", None),
            "region": enum_name(lora, "region"), "preset": enum_name(lora, "modem_preset"),
            "slot": getattr(lora, "channel_num", None),
            "offset": getattr(lora, "frequency_offset", None),
            "frequency": getattr(lora, "override_frequency", None),
            "duty_override": getattr(lora, "override_duty_cycle", None),
            "use_preset": getattr(lora, "use_preset", None), "channels": channels,
            "peer_count_cached": len(set(iface.nodes or {}) - {user.get("id")})}


PRIVATE = Path.home() / ".local/state/avs/phase3b"
APPROVAL = PRIVATE / "approved.json"
APPROVAL_SECONDS = 60
EU_LONG_FAST_HZ = 869_525_000
MAX_TEST_DBM = 5
USB_READY_SECONDS = 48


def profile_status(devices, links):
    """Compare readbacks on the owner thread. A match never authorizes TX."""
    sessions = {link.expected: link for link in links
                if isinstance(link, MeshtasticLink) and not link.simulated and link.expected
                and link._lease and link.is_connected()}
    if not all(devices.get(k, {}).get("node") == v and v in sessions for k, v in IDS.items()):
        return None
    try:
        key = (PRIVATE / "AVS_TEST.psk").read_bytes()
    except OSError:
        return "Private profile unavailable"
    expected = dict(region="EU_868", preset="LONG_FAST", slot=1, use_preset=True,
                    offset=0, frequency=0, duty_override=False, tx_enabled=True, tx_dbm=1,
                    mqtt=False, ignore_mqtt=True, config_ok_to_mqtt=False, uplink=False,
                    downlink=False, channels=[dict(index=0, role="PRIMARY", name="AVS_TEST")])
    for label, identity in IDS.items():
        mismatches = [field for field, value in expected.items() if devices[label].get(field) != value]
        if mismatches:
            return f"{label} · check " + ", ".join(mismatches)
        channels = sessions[identity]._iface.localNode.channels
        if not channels or len(key) != 32 or channels[0].settings.psk != key:
            return f"{label} · check private channel"
    return "AVS_TEST matched"


def approved_trial(links, request=None, *, console_release=None, session_release=None):
    """Require a fresh local operator release. Only a matching POST consumes it."""
    profile_ok = config.gpio_disabled() or config.simulate_gpio() or os.getenv("AVS_XIAO_PORT")
    if (busy() or not profile_ok or not config.forces_hardware()
            or (console_release is None and not (os.getenv("MESH_HMAC_KEY") and os.getenv("DASHBOARD_TOKEN")))):
        return None
    try:
        if PRIVATE.stat().st_mode & 0o077:
            return None
        release = console_release or session_release or json.loads(APPROVAL.read_text())
        key = (PRIVATE / "AVS_TEST.psk").read_bytes()
        if console_release is not None and release["kind"] != "TEXT":
            return None
        source, kind = release["source"], release["kind"]
        if (len(key) != 32 or source not in IDS or kind not in ("TEXT", *LEVELS)
                or release["hardware_erp_airtime_approved"] is not True
                or not 0 <= time.time() - release["issued"] < APPROVAL_SECONDS):
            return None
        pair = {}
        for link in links:
            if not isinstance(link, MeshtasticLink) or link.simulated:
                continue
            info = link.info()
            if not (info["connected"] and info["owned"] and info["usb_present"]
                    and info["transport"] == "serial"):
                continue
            d = info["device"]
            label = next((k for k, v in IDS.items() if v == d["node"]), None)
            if not label:
                continue
            local = link._iface.localNode
            radio = local.localConfig.lora
            if session_release is not None and (d["slot"] != 1 or radio.tx_power != 1
                                                or link.expected != d["node"]):
                return None
            if (label in pair or d["region"] != "EU_868" or d["preset"] != "LONG_FAST"
                    or not d["use_preset"] or d["slot"] not in (0, 1) or d["offset"] != 0 or d["frequency"] != 0
                    or release["observed_hz"][label] != EU_LONG_FAST_HZ
                    or d["duty_override"] is not False or not radio.tx_enabled or not radio.ignore_mqtt
                    or radio.config_ok_to_mqtt or not local.moduleConfig.HasField("mqtt")
                    or local.moduleConfig.mqtt.enabled or not 0 < radio.tx_power <= MAX_TEST_DBM
                    or radio.tx_power != release["tx_dbm"][label]
                    or d["channels"] != [{"index": 0, "role": "PRIMARY", "name": "AVS_TEST"}]
                    or local.channels[0].settings.psk != key
                    or any(c.settings.uplink_enabled or c.settings.downlink_enabled for c in local.channels)):
                return None
            pair[label] = link
        if pair.keys() != IDS.keys() or os.path.samefile(pair["A"].port, pair["B"].port):
            return None
        broadcast = release.get("broadcast") is True
        if request is None:
            return {"source": source, "kind": kind, "broadcast": broadcast}
        if request == (source, kind, broadcast):
            if console_release is None and session_release is None:
                APPROVAL.unlink()
            return pair[source]
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError):
        return None


def host_bridge(source, target):
    """Transfer the USB-reported identity to the other session's host-side inbox only."""
    a, b = source.info(), target.info()
    if not a.get("device", {}).get("node") or not b.get("device", {}).get("node"):
        return {"status": "BLOCKED"}
    if a["device"]["node"] == b["device"]["node"]:
        return {"status": "BLOCKED"}
    record = {"source": a["device"]["node"], "target": b["device"]["node"],
              "id": uuid.uuid4().hex, "status": "HOST ONLY", "radio_rx": False}
    target.host_inbox.append(record)
    return record


def compatibility(a, b, verified_region=None):
    if not a or not b:
        return "UNKNOWN"
    for key in ("region", "preset", "channels"):
        if not a.get(key) or not b.get(key) or "UNSET" in (a[key], b[key]):
            return "UNKNOWN"
        if a[key] != b[key]:
            return "INCOMPATIBLE"
    for key in ("slot", "offset", "frequency", "duty_override"):
        if a.get(key) != b.get(key):
            return "INCOMPATIBLE"
    if verified_region == a["region"] and a["use_preset"] and b["use_preset"]:
        return "OPERATOR VERIFIED"
    return "UNKNOWN"


def rf_test(source, target, region, text=None, timeout=30):
    """One direct transmission after operator verification of bands, region and channel."""
    a, b = (link.info().get("device") for link in (source, target))
    if (compatibility(a, b, region) != "OPERATOR VERIFIED" or not a["node"] or not b["node"]
            or a["node"] == b["node"] or source.simulated or target.simulated):
        return {"status": "BLOCKED"}
    token = uuid.uuid4().hex
    if text is None:
        payload = encode_alert(int(token[:2], 16), 1, 0, 300, int(a["node"][1:], 16))
    else:
        payload = (token + " " + text).encode()
    if len(payload) > 200:
        return {"status": "BLOCKED"}
    target.poll()
    requested = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    sent, packet_id = source.transmit_test(b["node"], payload, text is not None)
    result = {"source": a["node"], "dest": b["node"], "id": packet_id, "bytes": sent,
              "status": "FAIL", "peer_rx": False, "test_id": token, "requested": requested,
              "payload": payload.hex(), "signature": None, "reason": "FAILED"}
    if not sent or not packet_id:
        return result
    result["reason"] = "TIMEOUT"
    while time.monotonic() - start < timeout:
        for event in target.poll():
            if (event.get("from") == a["node"] and event["id"] == packet_id
                    and event["payload"] == payload.hex() and event["to"] == b["node"]
                    and event["portnum"] == (1 if text is not None else 256)
                    and not event["via_mqtt"] and event["monotonic"] >= start):
                result.update(status="PASS", reason=None, peer_rx=True, received=event["ts"],
                              latency_ms=round((event["monotonic"] - start) * 1000, 1),
                              rssi=event["rssi"], snr=event["snr"])
                if text is None:
                    result["alert"] = decode_alert(bytes.fromhex(event["payload"]))
                    result["signature"] = "VALID"
                else:
                    result["text"] = bytes.fromhex(event["payload"]).decode()
                return result
        time.sleep(0.1)
    return result


def validate_text(links, observed_hz, power, broadcast=False):
    """Single operator-authorized text per direction. No forwarding or retries."""
    from . import pair_monitor as monitor
    success = True
    for direction in ("AB", "BA"):
        source, dest = direction
        release = dict(issued=time.time(), hardware_erp_airtime_approved=True, kind="TEXT",
                       source=source, broadcast=broadcast, observed_hz=dict(zip("AB", observed_hz)), tx_dbm=dict(zip("AB", power)))
        sender = approved_trial(links, (source, "TEXT", broadcast), console_release=release)
        if not sender:
            print(direction, "BLOCKED at live RF checks", flush=True)
            success = False
            continue
        tx = monitor.start(sender, source, dest, "TEXT", "AVS " + direction + " " + uuid.uuid4().hex, broadcast=broadcast)
        while monitor.busy():
            time.sleep(0.1)
        time.sleep(3)
        rows = [r for r in monitor.history() if r["test_id"] == tx["test_id"]]
        print(json.dumps(rows), flush=True)
        success &= any(r["outcome"] == "RF VERIFIED" for r in rows)
    return success


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ports", nargs=2)
    parser.add_argument("--verified-region", help="attest physical bands, local permission and matching channel keys")
    parser.add_argument("--direction", choices=["AB", "BA", "both"])
    parser.add_argument("--text", help="omit for signed clear alert")
    parser.add_argument("--broadcast", action="store_true", help="use private channel broadcast to reach the peer")
    parser.add_argument("--approved-text-both", action="store_true",
                        help="confirm antennas, band, permission, ERP and available airtime for two texts")
    parser.add_argument("--observed-hz", type=int, nargs=2)
    parser.add_argument("--tx-dbm", type=int, nargs=2)
    args = parser.parse_args()
    if args.approved_text_both and not (args.observed_hz and args.tx_dbm):
        parser.error("Provide observed frequency and power for A and B")
    if args.direction or args.verified_region or args.text:
        parser.error("Use Radio Lab for one approved trial. Use --approved-text-both for paired validation.")
    for label, port in zip("AB", args.ports):
        if not os.path.exists(port):
            parser.error(f"Node {label} USB path unavailable")
    if config.forces_simulation() or os.path.samefile(*args.ports):
        parser.error("two distinct physical ports and non-simulation mode required")
    logging.disable(logging.CRITICAL)
    with ExitStack() as stack:
        links = []
        for name, port in zip("AB", args.ports):
            link = MeshtasticLink(name=name, port=port, simulated=False, expected=IDS[name])
            stack.callback(link.disconnect)
            links.append(link)
            link.connect(background=True)
        deadline = time.monotonic() + USB_READY_SECONDS
        while not all(link.is_connected() for link in links) and time.monotonic() < deadline:
            for link in links:
                link.retry()
            time.sleep(0.2)
        for link in links:
            info = link.info()
            if info.get("device"):
                for key in ("long", "short"):
                    info["device"].pop(key, None)
            print(json.dumps({k: info.get(k) for k in ("name", "port", "connected", "error", "device", "last_contact")}), flush=True)
        devices = {link.name: link.info().get("device") or {} for link in links}
        print("Reported settings", profile_status(devices, links))
        if not all(link.is_connected() for link in links):
            raise SystemExit("USB protocol or identity check failed")
        keys = [link._iface.localNode.channels[0].settings.psk for link in links]
        print("Private keys match", len(keys[0]) in (16, 32) and keys[0] == keys[1])
        if args.approved_text_both and not validate_text(links, args.observed_hz, args.tx_dbm, args.broadcast):
            raise SystemExit("Incomplete text validation")


if __name__ == "__main__":
    main()
