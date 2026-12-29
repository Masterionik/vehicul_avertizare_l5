"""APP names: readable node names for logs, events and the dashboard (L3).

Known ids come from `sdc.node_id_from_name` applied to the simulation vehicle names and to the
SIM_V2_NODE_ID / SIM_V3_NODE_ID environment variables; anything else shows as `node 0x1234abcd`.
Display only: no level, buzzer or LED behaviour depends on it.
"""

import os
import zlib

NODE_ID_MAX = 0xFFFFFFFF


def node_id_from_name(name):
    """Same CRC32 rule as sdc.packets.node_id_from_name (app may not import sdc)."""
    return zlib.crc32(str(name).encode("utf-8")) & NODE_ID_MAX


def known_names():
    """{node_id: name} for the ids the operator can recognise."""
    names = {}
    for name in ("V2", "V3"):
        names[node_id_from_name("vehicle-" + name)] = name
    for var, fallback in (("SIM_V2_NODE_ID", "V2"), ("SIM_V3_NODE_ID", "V3")):
        raw = os.environ.get(var)
        if not raw:
            continue
        try:
            names[int(raw, 0)] = raw if raw.isdigit() else fallback
        except ValueError:
            continue
    return names


def APP_node_name(node_id):
    """Readable label for a node id: the known name, or `node 0x1234abcd`."""
    return known_names().get(int(node_id)) or "node 0x%08x" % (int(node_id) & 0xFFFFFFFF)
