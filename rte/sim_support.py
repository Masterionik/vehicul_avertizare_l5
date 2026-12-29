"""Simulation support for the web and sim layers (NOT part of the L5 RTE function set).

``web`` and ``sim`` may only import ``rte``, so the few simulation hooks they need are exposed here.
They never act on real hardware: every setter is ignored unless the sensors are simulated.
Names deliberately do not start with ``RTE_`` so the documented L5 function list stays exact.
"""

import rte
from ioc import gpio_disabled, pin_table, IOC_bIsSimulated, IOC_vSimInjectVibrationEdges, IOC_vSimSetDistanceCm

SIM_DISTANCE_MIN_CM = 2
SIM_DISTANCE_MAX_CM = 400
SIM_DISTANCE_SLIDER_MAX_CM = 1000


def SIM_bSensorsSimulated():
    """True when distance sensor, vibration inputs and GPIO are simulated."""
    return IOC_bIsSimulated()


def SIM_bSetDistanceCm(distance_cm):
    """Set the simulated distance: 0 = no echo, 1-1000 cm (values outside 2-400 read as invalid).

    Returns True if applied (False for bad values or when the sensor is real hardware).
    """
    if type(distance_cm) is not int or not 0 <= distance_cm <= SIM_DISTANCE_SLIDER_MAX_CM:
        return False
    if not IOC_bIsSimulated() or gpio_disabled():
        return False
    IOC_vSimSetDistanceCm(distance_cm if distance_cm else None)
    return True


def SIM_bInjectVibrationEdges(count):
    """Inject `count` (1-50) vibration edges. Returns True if applied."""
    if type(count) is not int or not (1 <= count <= 50) or not IOC_bIsSimulated() or gpio_disabled():
        return False
    IOC_vSimInjectVibrationEdges(count)
    return True


def SIM_tGetLinks():
    """(meshtastic modem link, zigbee link) of the RTE; either can be None before RTE_vInit."""
    return rte._mesh, rte._zigbee


def reset_simulated_inputs(distance_cm, *, local_only=False):
    """Owner only. Check every source before consuming any pending stimulus."""
    links = () if local_only else SIM_tGetLinks()
    if gpio_disabled() or not SIM_bSensorsSimulated() or not all(
            link is not None and link.simulated is True for link in links):
        return False
    if not SIM_bSetDistanceCm(distance_cm):
        return False
    rte.RTE_u16GetVibrationEdges()
    for link in links:
        # Process queued frames normally for packet history and replay checks.
        # Only the owner injects simulated events. Never reset the link itself.
        while link.recv_alert() is not None:
            pass
    return True


def maintain_links():
    if rte._mesh:
        rte._mesh.retry()
    if rte._zigbee:
        rte._zigbee.retry()


def simulated_roundtrip(radio, message_id):
    """Two isolated simulated endpoints using normal signing, framing and replay checks."""
    cls = rte.MeshtasticLink if radio == "mesh" else rte.ZigbeeLink
    sender = cls(name="SIMULATED request", simulated=True, node_id=message_id)
    peer = cls(name="SIMULATED reply", simulated=True, node_id=message_id + 1)
    try:
        sender.connect()
        peer.connect()
        for src, dst, level in ((sender, peer, 1), (peer, sender, 0)):
            if not src.send_alert(1, level, 100):
                return False
            dst.transport.inject_rx(src.transport.sent_packets[-1])
            received = dst.recv_alert()
            if received != dict(node=src.node_id, seq=1, kind=1, level=level, distance_cm=100):
                return False
        return True
    finally:
        sender.disconnect()
        peer.disconnect()
