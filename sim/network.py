"""Owner-thread vehicle overlays. Position never participates in packet handling."""
from collections import deque
from math import isfinite
from time import time, monotonic

from . import vehicles
from sdc.pair_monitor import IDS

SOURCES = ("UNKNOWN", "SIMULATED", "MANUALLY CONFIGURED DEMO")
LABELS = (*IDS, *vehicles.VEHICLES)
settings = {}
changes = deque(maxlen=80)


def reset():
    settings.clear()
    changes.clear()


def configure(p):
    label = p.get("vehicle")
    if label not in LABELS:
        return 400, {"error": "Select a vehicle"}
    if "available" in p:
        if label not in vehicles.VEHICLES or type(p["available"]) is not bool:
            return 400, {"error": "Only virtual vehicles support simulated link loss"}
        vehicles.get_vehicle(label).available = p["available"]
        action = "SIMULATED recovery" if p["available"] else "SIMULATED loss"
    else:
        source, name = p.get("source"), p.get("name", "")
        if source not in SOURCES or not isinstance(name, str) or len(name) > 32:
            return 400, {"error": "Invalid source or name"}
        point = None
        if source == SOURCES[2]:
            point = [p.get("lat"), p.get("lon")]
            if not all(type(n) in (float, int) and -limit <= n <= limit and isfinite(n)
                       for n, limit in zip(point, (85, 180))):
                return 400, {"error": "Enter latitude ±85 and longitude ±180"}
        settings[label] = (name.strip(), source, point, monotonic())
        action = source
    changes.appendleft(dict(time=time(), vehicle=label, action=action))
    return 200, {"ok": True}


def snapshot():
    result = {}
    for i, label in enumerate(LABELS):
        name, source, point, start = settings.get(label, ("", SOURCES[0], None, 0))
        if source == SOURCES[1]:
            # Parallel synthetic routes on a repeating two-minute demo clock.
            point = [44.43 + i * .003, 26.09 + abs(60 - (monotonic() - start) % 120) * .0002]
        row = dict(name=name or "Vehicle " + label, source=source, point=point)
        if label in IDS:
            row.update(node=IDS[label], radio="Physical", model="XIAO" if label == "A" else "Wireless Paper")
        else:
            peer = vehicles.get_vehicle(label)
            row.update(node=f"!{peer.node_id:08x}", radio="SIMULATED", model=peer.board,
                       available=peer.available, last=peer.last)
        result[label] = row
    return dict(vehicles=result, changes=list(changes))


def reset_peers():
    for key in vehicles.VEHICLES:
        peer = vehicles.get_vehicle(key)
        peer.available = True
        peer.last = None
