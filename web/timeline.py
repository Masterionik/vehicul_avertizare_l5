"""Bounded event projection. Exclude arbitrary log text and message payloads."""
from collections import deque
from datetime import datetime
import re
import time

from sim import network

_lifecycle = deque(maxlen=60)
_connections = {}


def transition(action, vehicle="Pi", source="Runtime"):
    _lifecycle.appendleft(dict(time=time.time(), vehicle=vehicle, source=source,
                               kind="USB" if vehicle != "Pi" else "Runtime", detail=action, level="—"))


def stopped():
    transition("Stopped")
    _connections.clear()


def collect(pair, events):
    if not _connections:
        transition("Running observed")
    for key in ("A", "B"):
        connected = key in pair["nodes"]
        if _connections.get(key) != connected:
            transition("Protocol ready" if connected else "Offline", key, "Physical")
            _connections[key] = connected
    rows = list(_lifecycle)
    for change in network.changes:
        rows.append(dict(time=change["time"], vehicle=change["vehicle"], kind="Demo",
                         detail=change["action"], level="—", source="SIMULATED" if "SIMULATED" in change["action"] else "Operator"))
    for event in events:
        text = event["text"]
        match = re.search(r"level (?:\d -> )?([0-3])", text)
        if "remote alert" in text:
            vehicle = next((k for k in ("V2", "V3") if k in text), "Peer")
            if text.startswith("LoRa RF VERIFIED"):
                vehicle = next((k for k, identity in pair["ids"].items() if identity[1:] in text), "Peer")
            kind = "Remote"
        else:
            vehicle = "Pi"
            kind = "Impact" if "impact detected" in text else "Proximity" if match else "Runtime"
        source = "SIMULATED" if "SIMULATED" in text else "Physical"
        if kind == "Remote" and vehicle == "Peer" and not text.startswith("LoRa RF VERIFIED"):
            source = "Runtime"
        rows.append(dict(time=event["time"], vehicle=vehicle, kind=kind, source=source,
                         level=match[1] if match else "3" if kind == "Impact" else "—",
                         detail=text if kind != "Runtime" else "Runtime event"))
    labels = {identity: label for label, identity in pair["ids"].items()}
    for r in pair["history"]:
        payload = r.get("payload")
        rows.append(dict(time=datetime.fromisoformat(r["timestamp"]).timestamp(),
                         vehicle=labels.get(r["source"], r["source"]),
                         target=labels.get(r["dest"], r["dest"]),
                         kind=r["direction"], source="Physical" if r["provenance"] == "USB" else r["provenance"],
                         level=str(payload.get("level", "—")) if isinstance(payload, dict) else "—",
                         detail=f'{r["kind"]} · {r["outcome"]} · ID {r["packet_id"] or "—"}'))
    return sorted(rows, key=lambda row: row["time"], reverse=True)[:240]
