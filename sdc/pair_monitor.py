"""Bounded observations of the bench pair. Never consume a link's operational queue."""
from collections import deque
from threading import RLock
from time import monotonic
from datetime import datetime, timezone
from uuid import uuid4

from .packets import encode_alert, decode_alert, PacketError

IDS = {"A": "!62f9fd48", "B": "!43591484"}
LEVELS = {"CLEAR": 0, "CAUTION": 1, "WARNING": 2, "DANGER": 3, "IMPACT": 3}
_sequences = dict.fromkeys(IDS, 0)
TEXT_PREFIX = "AVS1:"
LIMIT = 60
_rows = deque(maxlen=LIMIT)
_lock = RLock()
TIMEOUT_SECONDS = 30
_pending = None


def _now():
    return datetime.now(timezone.utc).isoformat()


def busy():
    global _pending
    with _lock:
        if _pending and monotonic() - _pending["start"] >= TIMEOUT_SECONDS:
            record(**dict(_pending["tx"], direction="RESULT", timestamp=_now(), outcome="TIMEOUT"))
            _pending = None
        return _pending is not None


def start(link, source, dest, kind, text, *, broadcast=False, core_only=False, distance_cm=300, hybrid=False):
    """Submit once on the runtime thread. Never poll the operational RX queue."""
    global _pending
    token = uuid4().hex
    src, dst = IDS[source], IDS[dest]
    is_text = kind == "TEXT"

    with _lock:
        if busy() or kind not in ("TEXT", *LEVELS):
            raise ValueError("invalid or pending RF test")
        if is_text:
            raw = text.encode()
        else:
            _sequences[source] = (_sequences[source] + 1) & 255
            raw = encode_alert(_sequences[source], 2 if kind == "IMPACT" else 1,
                               LEVELS[kind], distance_cm, int(src[1:], 16))
        # Core-only peers can carry the unchanged signed AVS frame as ASCII.
        wrapped = core_only and not is_text
        wire = (TEXT_PREFIX + raw.hex()).encode() if wrapped else raw
        start_time, ts = monotonic(), _now()
        sent, packet_id = link.transmit_test("^all" if broadcast else dst, wire, is_text or wrapped)
        ok = sent == len(wire) and bool(packet_id)
        tx = record(source=src, dest=dst, broadcast=broadcast, timestamp=ts, direction="TX", kind=kind,
                    packet_id=packet_id, test_id=token, provenance="USB", wrapped=wrapped, hybrid=hybrid,
                    outcome="SUBMITTED" if ok else "FAILED",
                    payload=text if is_text else decode_alert(raw), signature=None if is_text else "SIGNED")
        if ok:
            _pending = dict(tx=tx, start=start_time, raw=wire.hex(), port=1 if is_text or wrapped else 256)
        return tx


def record(**fields):
    row = dict(packet_id=None, test_id=None, signature=None, latency_ms=None, rssi=None, snr=None)
    row.update(fields)
    with _lock:
        _rows.appendleft(row)
    return row


def history():
    with _lock:
        busy()
        return [dict(row) for row in _rows]


def clear():
    global _pending
    with _lock:
        _pending = None
        _rows.clear()


def observe(event, receiver, text_port):
    """Return true only for the first exact destination callback during a live trial."""
    src, dst = event.get("from"), event.get("to")
    broadcast = dst in ("^all", "!ffffffff")
    if ((not broadcast and dst != receiver) or src == receiver
            or src not in IDS.values() or receiver not in IDS.values()):
        return
    signature = None
    if event["portnum"] == text_port:
        kind, payload = "TEXT", event["text"]
    else:
        kind = "PRIVATE"
        try:
            payload = decode_alert(bytes.fromhex(event["payload"]))
        except PacketError:
            payload, signature = None, "INVALID"
        else:
            kind, signature = "AVS", "VALID"
    global _pending
    with _lock:
        extra = dict(outcome="UNVERIFIED")
        if busy():
            tx = _pending["tx"]
            elapsed = event.get("monotonic", -1) - _pending["start"]
            if (tx["wrapped"] and kind == "TEXT" and payload.startswith(TEXT_PREFIX)
                    and payload.encode().hex() == event["payload"]):
                try:
                    frame = bytes.fromhex(payload[len(TEXT_PREFIX):])
                    payload = decode_alert(frame)
                except (ValueError, PacketError):
                    payload, signature = None, "INVALID"
                else:
                    kind, signature = "AVS", "VALID"
            if (not event["via_mqtt"] and 0 <= elapsed < TIMEOUT_SECONDS
                    and broadcast == tx["broadcast"]
                    and (src, receiver, event["id"]) == (tx["source"], tx["dest"], tx["packet_id"])
                    and event["portnum"] == _pending["port"] and event["payload"] == _pending["raw"]
                    and payload == tx["payload"]):
                extra.update(outcome="RF VERIFIED", test_id=tx["test_id"], latency_ms=round(elapsed * 1000, 1))
                if tx["wrapped"]:
                    event["alert_frame"] = frame.hex()
                    extra["wrapped"] = True
                _pending = None
        if broadcast and extra["outcome"] != "RF VERIFIED":
            return False
        record(source=src, dest=receiver, broadcast=broadcast, timestamp=event["ts"], direction="RX", kind=kind,
               packet_id=event["id"], payload=payload, signature=signature,
               provenance="MQTT" if event["via_mqtt"] else "USB", **extra,
               rssi=event["rssi"], snr=event["snr"])
        return extra["outcome"] == "RF VERIFIED"


def acknowledge(event, receiver, request_id, reason):
    """Match routing responses independently, including those after peer reception."""
    if not request_id or event["via_mqtt"] or event["to"] != receiver:
        return
    with _lock:
        for tx in tuple(_rows):
            if (tx["direction"] == "TX" and tx["provenance"] == "USB"
                    and not tx.get("broadcast") and tx["packet_id"] == request_id and tx["source"] == receiver
                    and tx["dest"] == event["from"] and not tx.get("ack")):
                tx["ack"] = "ACKNOWLEDGED" if reason == "NONE" else "NACK " + str(reason)
                record(direction="ACK", timestamp=event["ts"], source=event["from"], dest=receiver,
                       kind="ROUTING", provenance="USB", packet_id=request_id, test_id=tx["test_id"],
                       outcome=tx["ack"], payload=None, rssi=event["rssi"], snr=event["snr"])
                return tx["ack"]
