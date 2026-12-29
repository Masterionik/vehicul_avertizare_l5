"""ALR: alert manager. Buzzer and LED patterns (no PWM), radio alerts, remote alert handling.

Green stays on at proximity levels 0-2. Red indicates danger, impacts and remote alerts.
Buzzer patterns: level 1 = 200 ms on / 800 ms off, level 2 = 200 / 300, level 3 = continuous.
Impact = 2 s continuous buzzer + rapid LED flashing. A remote alert = two short beeps and the LED on
for its hold time (2.5 x the sender period of the radio it arrived on: zigbee 2.5 s, mesh/LoRa 12.5 s).
A beep sounds only for a NEW alert or an ESCALATION (higher level, or kind impact), not for every packet.
The same (node, kind, level) seen within 2 s on both radios counts as one alert. The last 5 remote
alerts are kept. Radio alerts are sent while level >= 2 or an impact is active, Zigbee at most once per
1 s and Meshtastic at most once per 5 s (LoRa airtime is scarce).

``AlertManager`` is pure logic (explicit time, returns actions); ``ALR_vStep`` does the RTE I/O.
Buzzer and LED are ALWAYS forced off by ``ALR_vShutdown``.
"""

from rte.outputs import set_green_led
from rte import (RTE_KIND_IMPACT, RTE_KIND_PROXIMITY, RTE_tGetMeshAlert, RTE_tGetZigbeeAlert,
                 RTE_u16SendMeshAlert, RTE_u16SendZigbeeAlert, RTE_vSetBuzzer, RTE_vSetLed,
                 RTE_vWriteRemoteAlertLevel)

from rte.sim_support import SIM_bSensorsSimulated, SIM_tGetLinks
from .names import APP_node_name

ALR_LEVEL_PATTERNS_MS = {1: (200, 1000), 2: (200, 500)}     # level: (on time, period)
ALR_IMPACT_BUZZER_MS = 2000
ALR_IMPACT_LED_TOGGLE_MS = 100
ALR_REMOTE_BEEP_MS = 150                                    # two beeps: on, off, on, off, each 150 ms
ALR_REMOTE_HOLD_MS = {"zigbee": 2500, "mesh": 12500}        # 2.5 x the sender period of each radio
ALR_DEDUP_WINDOW_MS = 2000                                  # same (node, kind, level) on both radios = one alert
ALR_REMOTE_HISTORY = 5                                      # last remote alerts kept
ALR_TX_PERIOD_MS = {"zigbee": 1000, "mesh": 5000}
ALR_RX_DRAIN_MAX = 8


class AlertManager:
    def __init__(self):
        self.reset_local()
        self._remote_beep_start = None
        self._remote_hold_until = -1
        self._remote_level = 0
        self.remote_alerts = []                            # last ALR_REMOTE_HISTORY alerts, newest first
        self.last_remote = None
        self._active_source = None
        self._last_tx = dict.fromkeys(ALR_TX_PERIOD_MS)
        self._now_ms = 0

    def reset_local(self):
        """Clear local patterns without disturbing remote holds, history or TX timing."""
        self._level = 0
        self._level_since = 0
        self._impact_prev = 0
        self._impact_start = None

    def on_remote(self, now_ms, alert, radio):
        """Register a valid alert received from another node over ``radio``.

        The same (node, kind, level) within ALR_DEDUP_WINDOW_MS counts as one alert: no history entry,
        no beep. A beep sounds only for a new alert or an escalation (higher level, or kind impact).
        """
        entry = {"radio": radio, "received_ms": now_ms, "age_s": 0.0,
                "node": alert["node"], "name": APP_node_name(alert["node"]),
                "kind": alert["kind"], "level": alert["level"],
                "distance_cm": alert["distance_cm"], "seq": alert.get("seq")}
        if alert.get("receiver"):
            entry.update(receiver=alert["receiver"], provenance=alert["provenance"])
        source = (alert["node"], bool(alert.get("simulated")))
        if ((alert.get("receiver") or alert.get("simulated")) and not alert["level"]
                and alert["kind"] == RTE_KIND_PROXIMITY and self._active_source == source):
            self._remote_hold_until = now_ms
            self._remote_beep_start = None
            self._active_source = None
        self.last_remote = entry
        if any(a["node"] == entry["node"] and a["kind"] == entry["kind"] and
               a["level"] == entry["level"] and now_ms - a["received_ms"] < ALR_DEDUP_WINDOW_MS
               for a in self.remote_alerts):
            return
        self.remote_alerts.insert(0, entry)
        del self.remote_alerts[ALR_REMOTE_HISTORY:]
        if alert["level"] >= 1 or alert["kind"] == RTE_KIND_IMPACT:
            escalated = (now_ms >= self._remote_hold_until or alert["level"] > self._remote_level
                         or alert["kind"] == RTE_KIND_IMPACT)
            if escalated:
                self._remote_beep_start = now_ms
            self._active_source = source
            self._remote_level = alert["level"]
            self._remote_hold_until = now_ms + ALR_REMOTE_HOLD_MS[radio]

    def remote_level(self, now_ms):
        return self._remote_level if now_ms < self._remote_hold_until else 0

    def _remote_beep(self, now_ms):
        if self._remote_beep_start is None:
            return 0
        step = (now_ms - self._remote_beep_start) // ALR_REMOTE_BEEP_MS
        return 1 if 0 <= step < 4 and step % 2 == 0 else 0

    def update(self, now_ms, level, impact, distance_cm):
        """Compute outputs. Returns ``{"buzzer", "led", "send": [(radio, kind, level, distance_cm)]}``.

        The remote alert history is refreshed here so that ``age_s`` follows the node clock.
        """
        self._now_ms = now_ms
        for a in self.remote_alerts:
            a["age_s"] = round((now_ms - a["received_ms"]) / 1000.0, 1)
        if self.last_remote is not None:
            self.last_remote["age_s"] = round((now_ms - self.last_remote["received_ms"]) / 1000.0, 1)
        if level != self._level:
            self._level, self._level_since = level, now_ms
        if impact and not self._impact_prev:
            self._impact_start = now_ms
        self._impact_prev = 1 if impact else 0

        impact_on = self._impact_start is not None and now_ms - self._impact_start < ALR_IMPACT_BUZZER_MS
        impact_led = impact_on and ((now_ms - self._impact_start) // ALR_IMPACT_LED_TOGGLE_MS) % 2 == 0

        if level >= 3:
            local = 1
        elif level in ALR_LEVEL_PATTERNS_MS:
            on_ms, period = ALR_LEVEL_PATTERNS_MS[level]
            local = 1 if (now_ms - self._level_since) % period < on_ms else 0
        else:
            local = 0

        if impact_on:
            buzzer, led = 1, int(impact_led)
        elif level:
            buzzer, led = local, int(level >= 3)
        else:
            buzzer, led = self._remote_beep(now_ms), int(now_ms < self._remote_hold_until)

        send = []
        if level >= 2 or impact_on:
            kind, send_level = (RTE_KIND_IMPACT, 3) if impact_on else (RTE_KIND_PROXIMITY, level)
            for radio, period in ALR_TX_PERIOD_MS.items():
                last = self._last_tx[radio]
                if last is None or now_ms - last >= period:
                    self._last_tx[radio] = now_ms
                    send.append((radio, kind, send_level, distance_cm))
        return {"buzzer": buzzer, "led": led, "send": send}

    @property
    def active(self):
        return bool(self._level >= 1 or self._impact_prev or self._now_ms < self._remote_hold_until)


_SENDERS = {"zigbee": RTE_u16SendZigbeeAlert, "mesh": RTE_u16SendMeshAlert}


def ALR_vShutdown():
    """Force buzzer and LED off. Safe to call at any time."""
    try:
        RTE_vSetBuzzer(0)
    finally:
        try:
            RTE_vSetLed(0)
        finally:
            set_green_led(0)


def ALR_vStep(manager, now_ms, level, impact, distance_cm, on_rx=None, on_tx=None, buzzer_min=0, led_min=0):
    """Poll both radios for remote alerts, apply buzzer/LED outputs, send alerts.

    ``on_rx(radio, alert)`` / ``on_tx(radio, kind, level)`` are optional notification hooks.
    ``buzzer_min`` / ``led_min`` (0/1) keep an output on for a manual test pulse; alerts preempt tests.
    Returns the actions dict from ``AlertManager.update``.
    """
    mesh, zigbee = SIM_tGetLinks()
    for radio, getter, link in (("zigbee", RTE_tGetZigbeeAlert, zigbee), ("mesh", RTE_tGetMeshAlert, mesh)):
        for _ in range(ALR_RX_DRAIN_MAX):
            alert = getter()
            if alert is None:
                break
            if link is not None and link.simulated and not SIM_bSensorsSimulated():
                continue
            manager.on_remote(now_ms, dict(alert, simulated=bool(link and link.simulated)), radio)
            if on_rx:
                on_rx(radio, alert)
    RTE_vWriteRemoteAlertLevel(manager.remote_level(now_ms))
    actions = manager.update(now_ms, level, impact, distance_cm)
    if not manager.active:
        actions["buzzer"] = int(bool(buzzer_min))
        actions["led"] = int(bool(led_min))
    # Switch off the previous colour first. Keep green dark between impact flashes.
    actions["green_led"] = int(not actions["led"] and not impact)
    if not actions["green_led"]:
        set_green_led(0)
    RTE_vSetLed(actions["led"])
    RTE_vSetBuzzer(actions["buzzer"])
    if actions["green_led"]:
        set_green_led(1)
    for radio, kind, send_level, distance in actions["send"]:
        sent = _SENDERS[radio](kind, send_level, distance)
        if sent > 0 and on_tx:
            on_tx(radio, kind, send_level)
    return actions
