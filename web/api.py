"""API logic of the dashboard, independent of Django: every function returns ``(http_status, dict)``.

Views (``web/views.py``) only parse the request and call these functions. Nothing here touches the
hardware directly: values come from RTE signals and the runtime status, actuation is a request that
the single runtime thread executes (``app.node``), and simulation hooks go through ``rte.sim_support``.
"""

from __future__ import annotations

import time
from functools import wraps

from app import demo
from app.alr import ALR_REMOTE_HOLD_MS
from app import jobs as JOBS
from app import node
from app.names import APP_node_name
from rte import (RTE_u8GetMeshStatus, RTE_u8GetZigbeeStatus, RTE_u8ReadAlertLevel,
                 RTE_u8ReadRemoteAlertLevel, RTE_u16ReadDistanceCm, RTE_u16SendMeshText,
                 RTE_u16SendZigbeeAlert)
from rte.sim_support import gpio_disabled, SIM_bInjectVibrationEdges, SIM_bSensorsSimulated, SIM_bSetDistanceCm
from sim import devices, vehicles

PULSE_DEFAULT_MS = 500
PULSE_MAX_MS = 2000
EVENTS_IN_STATE = 30
MESH_TEST_TEXT = "TEST-MESH Pi proximity-warning"


def _stop_demo():
    if demo.state["running"]:
        demo.stop(node.NODE_tRuntime())


node.on_shutdown(_stop_demo)
node.on_shutdown(devices.close)
node.on_shutdown(vehicles.reset_vehicles)


def owned(fn):
    @wraps(fn)
    def call(*args, **kwargs):
        try:
            return node.execute(fn, *args, **kwargs)
        except (RuntimeError, TimeoutError):
            return _err(503, "runtime unavailable")
    return call


def parse_int(value):
    """Real int, or a string of digits (form posts); anything else (bool, float, None, text) -> None."""
    if type(value) is int:
        return value
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return None


def parse_confirm(value):
    return value is True or (isinstance(value, str) and value.strip().lower() in ("true", "1", "yes"))


def _err(status, message):
    return status, {"ok": False, "error": message}


# ----------------------------------------------------------------------------- state
def _link_state(info, last_rx_age_s=None):
    return {"connected": bool(info.get("connected")), "state": info.get("state") or "disconnected",
            "owned": info.get("owned", False), "usb_present": info.get("usb_present", False),
            "transport": info.get("transport"), "simulated": info.get("simulated"), "node_id": info.get("node_id"),
            "node_name": APP_node_name(info.get("node_id")) if info.get("node_id") is not None else None,
            "stats": info.get("stats", {}), "error": info.get("error"),
            "last_rx_age_s": last_rx_age_s}


def _age_s(received_ms, now_ms):
    return None if received_ms is None else round(max(0, now_ms - received_ms) / 1000.0, 1)


def state(*, instruments=False):
    """Everything the dashboard shows, in one JSON document (polled every 500 ms)."""
    status = node.NODE_tGetStatus()
    radios = devices.radio_info()
    now_ms = int(time.monotonic() * 1000)
    mesh = _link_state(radios["meshtastic"], _age_s(status["last_rx_ms"].get("mesh"), now_ms))
    zigbee = _link_state(radios["zigbee"], _age_s(status["last_rx_ms"].get("zigbee"), now_ms))
    mesh["expected"] = radios["meshtastic"].get("expected")
    mesh["connected"] = bool(RTE_u8GetMeshStatus())
    zigbee["connected"] = bool(RTE_u8GetZigbeeStatus())
    sensors_simulated = not gpio_disabled() and bool(SIM_bSensorsSimulated())
    remote = status["last_remote_alert"]
    if remote:
        remote["age_s"] = _age_s(remote.pop("received_ms"), now_ms)
    alerts = [dict(a) for a in status["remote_alerts"]][:5]
    for a in alerts:
        a["age_s"] = _age_s(a.pop("received_ms"), now_ms)
    events = node.NODE_lGetEvents()[-EVENTS_IN_STATE:]
    return {
        "time": time.time(),
        "running": status["running"],
        "distance_cm": status["distance_cm"],
        "sensor_status": status["sensor_status"],
        "sample_age_ms": status["sample_age_ms"],
        "vibration_state": status["vibration_state"],
        "impact_min_edges": status["impact_min_edges"],
        "alert_pattern": status["alert_pattern"],
        "output_source": "DISABLED" if gpio_disabled() else ("SIMULATED" if sensors_simulated else "GPIO"),
        "sensor_fault": status["sensor_fault"],
        "no_target": status["no_target"],
        "trend": status["trend"],
        "level": status["level"],
        "buzzer": status["buzzer"],
        "led": status["led"],
        "green_led": status["green_led"],
        "impact": status["impact"],
        "remote_level": RTE_u8ReadRemoteAlertLevel(),
        "last_remote_alert": remote,
        "remote_alerts": alerts,
        **(dict(hold_ms=ALR_REMOTE_HOLD_MS, uptime=status.get("uptime"),
                xiao_connected=radios.get("xiao", {}).get("connected")) if instruments else {}),
        "mesh": mesh,
        "zigbee": zigbee,
        "simulation": {
            "sensors": sensors_simulated,
            "meshtastic": bool(mesh["simulated"]),
            "zigbee": bool(zigbee["simulated"]),
            "any": sensors_simulated or bool(mesh["simulated"]) or bool(zigbee["simulated"]),
        },
        "counters": status["counters"],
        "vibration_edges_total": status["vibration_edges_total"],
        "impacts_total": status["impacts_total"],
        "report": status["report"],
        "events": events,
        "server_time": time.time(),
    }


# ------------------------------------------------------------------------- actuators
def pulse(output, duration_ms=None):
    """Buzzer or LED test pulse (default 500 ms, at most 2 s, then off automatically)."""
    if output not in ("buzzer", "led"):
        return _err(400, "output must be buzzer or led")
    duration = PULSE_DEFAULT_MS if duration_ms is None else parse_int(duration_ms)
    if duration is None or not 1 <= duration <= PULSE_MAX_MS:
        return _err(400, "duration_ms must be 1-%d" % PULSE_MAX_MS)
    if not node.NODE_bIsRunning():
        return _err(503, "runtime is not running")
    if node.NODE_tModeState()["subsystems"]["sensors"]["state"] == "disabled":
        return _err(409, "GPIO disabled")
    if node.NODE_bAlertActive():
        return _err(409, "refused: a real alert is active")
    if not node.NODE_bRequestPulse(output, duration):
        return _err(409, "refused: a real alert is active")
    return 200, {"ok": True, "output": output, "duration_ms": duration}


def outputs_off():
    """Emergency stop: cancel test pulses and force buzzer and LED off."""
    if node.NODE_bIsRunning():
        node.execute(node.NODE_vClearPulses)
    return 200, {"ok": True}


def mode_state():
    """GET /api/mode/ (D4): mode, source and the per-subsystem state."""
    snapshot = node.NODE_tModeState()
    for name, row in snapshot["subsystems"].items():
        state = row["state"]
        row["status"] = {"real": "READY", "offline": "DISCONNECTED"}.get(state, state.upper())
        if row.get("reason", "").startswith("DISABLED"):
            row["status"] = "DISABLED"
        elif state == "offline" and name != "sensors":
            info = devices.radio_info()[name]
            if info.get("state") == "connecting":
                row["status"] = "CONNECTING"
            elif info.get("error"):
                row["status"] = "ERROR"
        elif state == "real" and name == "zigbee":
            row.update(status="DEGRADED", reason="Serial open only, peer unverified")
    return 200, {"ok": True, **snapshot}


def set_mode(mode, confirm):
    """POST /api/mode/ with {mode, confirm: true} (D4): stop, switch, start again."""
    result = node.transition(mode, confirm)
    return (200, result) if result.get("ok") else (409, result)


def distance_read():
    """Latest ultrasonic measurement taken by the runtime thread."""
    if not node.NODE_bIsRunning():
        return _err(503, "runtime is not running")
    status = node.NODE_tGetStatus()
    return 200, {"ok": True, "distance_cm": status["distance_cm"], "valid": status["distance_cm"] is not None,
                 "sensor_fault": status["sensor_fault"]}


@owned
def mesh_test(text=MESH_TEST_TEXT):
    if not devices.radio_info()["meshtastic"].get("simulated"):
        return _err(409, "RF blocked. Use the verified pair diagnostic.")
    sent = RTE_u16SendMeshText(text)
    if sent <= 0:
        return _err(502, "Meshtastic link is not connected")
    return 200, {"ok": True, "sent_bytes": sent, "simulated": bool(devices.radio_info()["meshtastic"].get("simulated"))}


# ------------------------------------------------------------------------ simulation
@owned
def sim_reset():
    if not node.reset_scenario():
        return _err(409, "Requires SIMULATED GPIO and both radios, with no other test job running")
    return 200, {"ok": True, "source": "SIMULATED", "distance_cm": demo.CLEAR_CM}


@owned
def sim_distance(value):
    distance = parse_int(value)
    if distance is None or not 0 <= distance <= 1000:
        return _err(400, "distance_cm must be an integer 0-1000 (0 = no echo)")
    if not SIM_bSetDistanceCm(distance):
        return _err(403, "the distance sensor is real hardware, not simulated")
    return 200, {"ok": True, "distance_cm": distance}


@owned
def sim_vibration(count):
    edges = parse_int(count)
    if edges is None or not 1 <= edges <= 50:
        return _err(400, "count must be an integer 1-50")
    if not SIM_bInjectVibrationEdges(edges):
        return _err(403, "the vibration input is real hardware, not simulated")
    return 200, {"ok": True, "edges": edges}


@owned
def sim_remote_alert(vehicle, script, radio="mesh"):
    result = vehicles.send_scripted_alert(str(vehicle), str(script), str(radio))
    if not result["ok"]:
        return 400 if result["message"].startswith("unknown") else 502, {"error": result["message"], **result}
    if not result["delivered"]:
        return 409, {"error": result["message"], **result}
    return 200, result


# ----------------------------------------------------------------------------- tests
def _wait(predicate, timeout_s=1.5):
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        if predicate():
            return True
        time.sleep(0.05)
    return predicate()


def _result(name, status, detail):
    simulated = (devices.radio_info()[name].get("simulated") if name in ("meshtastic", "zigbee")
                 else not gpio_disabled() and SIM_bSensorsSimulated() and name != "rte")
    if simulated and "SIMULATED" not in detail:
        detail = "SIMULATED " + detail
    outcome = {"SKIP": "SKIPPED", "REFUSED": "BLOCKED"}.get(status, status)
    if simulated and status == "PASS":
        outcome = "SIMULATED"
    return {"name": name, "status": status, "detail": detail, "outcome": outcome,
            "simulated": bool(simulated)}


def _t_buzzer_led():
    if not node.NODE_bIsRunning():
        return _result("buzzer_led", "FAIL", "runtime is not running")
    if node.NODE_bAlertActive():
        return _result("buzzer_led", "SKIP", "a real alert is active")
    if not (node.NODE_bRequestPulse("buzzer", 300) and node.NODE_bRequestPulse("led", 300)):
        return _result("buzzer_led", "FAIL", "pulse request refused")
    ok = _wait(lambda: node.NODE_tGetStatus()["buzzer"] == 1 and node.NODE_tGetStatus()["led"] == 1)
    return _result("buzzer_led", "PASS" if ok else "FAIL",
                   "buzzer and LED switched on for 300 ms" if ok else "outputs did not switch on")


def _t_ultrasonic():
    if not node.NODE_bIsRunning():
        return _result("ultrasonic", "FAIL", "runtime is not running")
    ok = _wait(lambda: node.NODE_tGetStatus()["distance_cm"] is not None)
    distance = node.NODE_tGetStatus()["distance_cm"]
    if ok and 2 <= distance <= 400:
        return _result("ultrasonic", "PASS", "valid reading: %d cm" % distance)
    return _result("ultrasonic", "FAIL", "no valid echo (check wiring, ECHO divider and target distance)")


def _t_vibration():
    if not node.NODE_bIsRunning():
        return _result("vibration", "FAIL", "runtime is not running")
    before = node.NODE_tGetStatus()["vibration_edges_total"]
    if SIM_bSensorsSimulated():
        node.execute(SIM_bInjectVibrationEdges, 1)
        ok = _wait(lambda: node.NODE_tGetStatus()["vibration_edges_total"] > before)
        return _result("vibration", "PASS" if ok else "FAIL",
                       "1 simulated edge counted" if ok else "injected edge was not counted")
    ok = _wait(lambda: node.NODE_tGetStatus()["vibration_edges_total"] > before, 3.0)
    return _result("vibration", "PASS" if ok else "FAIL",
                   "edge counted" if ok else "no edge within 3 s: tap the sensor and run the test again")


def _t_mesh():
    if not RTE_u8GetMeshStatus():
        return _result("meshtastic", "FAIL", "link not connected")
    if not devices.radio_info()["meshtastic"].get("simulated"):
        return _result("meshtastic", "BLOCKED", "Use the verified pair test for RF")
    sent = node.execute(RTE_u16SendMeshText, MESH_TEST_TEXT)
    simulated = devices.radio_info()["meshtastic"].get("simulated")
    suffix = " (SIMULATED)" if simulated else ""
    return _result("meshtastic", "PASS" if sent > 0 else "FAIL", "%d bytes sent%s" % (max(sent, 0), suffix))


def _t_zigbee():
    if not RTE_u8GetZigbeeStatus():
        return _result("zigbee", "FAIL", "link not connected")
    if not devices.radio_info()["zigbee"].get("simulated"):
        return _result("zigbee", "BLOCKED", "serial open only, no verified peer")
    sent = node.execute(RTE_u16SendZigbeeAlert, 1, 0, 300)
    simulated = devices.radio_info()["zigbee"].get("simulated")
    suffix = " (SIMULATED)" if simulated else ""
    return _result("zigbee", "PASS" if sent > 0 else "FAIL", "%d bytes sent%s" % (max(sent, 0), suffix))


def _t_rte():
    problems = []
    if not 0 <= RTE_u8ReadAlertLevel() <= 3:
        problems.append("alert level out of range")
    if not 0 <= RTE_u8ReadRemoteAlertLevel() <= 3:
        problems.append("remote level out of range")
    distance = RTE_u16ReadDistanceCm()
    if not (distance == 0xFFFF or 0 <= distance <= 400):
        problems.append("distance signal out of range")
    if not node.NODE_bIsRunning():
        problems.append("runtime is not running")
    return _result("rte", "FAIL" if problems else "PASS", "; ".join(problems) or "signals in range, runtime running")


TESTS = {"buzzer_led": _t_buzzer_led, "ultrasonic": _t_ultrasonic, "vibration": _t_vibration,
         "meshtastic": _t_mesh, "zigbee": _t_zigbee, "rte": _t_rte}


def tests_list():
    return 200, {"tests": list(TESTS), "jobs": sorted(JOBS.JOBS),
                 "results": list(node.NODE_tTestResults().values())}


def tests_run(name):
    """Run one component test, or all of them with ``name == "all"``.

    A D5 hardware job is not run inside the request: it is handed to the runtime thread and its
    result appears later in ``test_results()``. The response says so instead of pretending it ran.
    """
    if name == "all":
        return 200, {"results": [_component(key) for key in TESTS]}
    if name not in TESTS:
        if name not in JOBS.JOBS:
            return _err(404, "unknown test")
        if not node.NODE_bIsRunning():
            return _err(503, "runtime is not running")
        immediate = node.execute(node.NODE_bRequestJob, name)
        if immediate is None:
            return 202, {"results": [{"name": name, "status": "RUNNING",
                                      "detail": "job queued in the runtime thread", "data": {}}]}
        return 200, {"results": [immediate]}
    return 200, {"results": [_component(name)]}


def _component(name):
    if (name in ("buzzer_led", "vibration", "ultrasonic") and
            node.NODE_tModeState()["subsystems"]["sensors"]["state"] == "disabled"):
        return _result(name, "BLOCKED", "GPIO disabled")
    result = TESTS[name]()
    if node.NODE_bIsRunning():
        node.execute(node.record_component, result)
    return result


# ------------------------------------------------------------------------------ demo
# The demo is a job: the runtime thread advances it one step per tick, so the API only queues it
# and reports what happened. A request never runs hardware work by itself.


def demo_start():
    if not node.NODE_bIsRunning():
        return _err(503, "runtime is not running")
    immediate = node.execute(node.NODE_bRequestJob, "demo")
    if immediate is None:
        return 202, {"result": {"name": "demo", "status": "RUNNING",
                                "detail": "demo queued in the runtime thread", "data": demo.status()}}
    status = 409 if immediate["status"] == JOBS.REFUSED else 200
    return status, {"result": immediate}


def demo_status():
    return 200, demo.status()


def demo_stop():
    if not demo.state["running"]:
        return _err(400, "the demo is not running")
    result = node.execute(lambda: demo.stop(node.NODE_tRuntime()))
    return 200, {"result": result}


# --------------------------------------------------------------------------- devices
def devices_state():
    return 200, {"radios": devices.radio_info(), "vehicles": vehicles.list_vehicles(),
                 "devices": devices.list_devices(), "log": devices.device_log()[-50:]}


@owned
def devices_scan():
    return 200, devices.scan()


@owned
def devices_add_tcp(host, port=None):
    parsed = 4403 if port in (None, "") else parse_int(port)
    result = devices.add_tcp(host, parsed if parsed is not None else -1)
    return (200 if result["ok"] else 400), result


@owned
def device_action(device_id, action, confirm=False):
    if action == "connect":
        result = devices.connect(device_id)
    elif action == "test":
        result = devices.send_test(device_id)
    elif action == "disconnect":
        result = devices.disconnect(device_id, confirm=confirm)
    elif action == "remove":
        result = devices.remove(device_id, confirm=confirm)
    else:
        return _err(404, "unknown action")
    if result["ok"]:
        return 200, result
    message = result.get("message", "")
    status = 404 if message == "device not found" else 400 if message == "confirmation required" else 409
    return status, {"error": message, **result}
