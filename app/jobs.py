"""JOBS: hardware test jobs executed by the runtime thread (Prompt 2, D5).

Each job is a generator advanced one step per runtime tick, so the 100 ms cadence is never
blocked. A job receives the runtime object and its parameters, yields once per step, and returns
a result dict with the raw data. Jobs that only make sense on real hardware are refused in
simulation; radio loopback tests work in simulation.

Results carry name, status, detail and data. A display outcome may refine the legacy status.
"""

import statistics

from diag import DIAG_vLog
from rte import (RTE_READ_FAULT, RTE_READ_VALID,
                 RTE_u16GetVibrationEdges, RTE_u16ReadDistanceCm,
                 RTE_u8GetDistanceReadStatus, RTE_u8GetVibrationState)
from rte.sim_support import SIM_bSensorsSimulated

PASS = "PASS"
FAIL = "FAIL"
REFUSED = "REFUSED"

MAX_PULSE_MS = 2000            # same rule as the manual pulse request
BURST_READS_MAX = 100          # ultrasonic burst: at most 100 reads, one per step
WATCH_SECONDS_MAX = 30         # vibration watch: at most 30 seconds
MAX_STEPS = 400                # a job never runs longer than this


def _result(name, status, detail, data):
    return {"name": name, "status": status, "detail": detail, "data": data}


def _refused(name, reason):
    return _result(name, REFUSED, reason, {})


def _step_edges(runtime):
    # The node reads the destructive counter once for both IMP and diagnostics.
    return runtime.step_edges if hasattr(runtime, "step_edges") else RTE_u16GetVibrationEdges()


OUTPUT_JOBS = ("buzzer_pulse", "led_pulse", "buzzer_vibration")


def cancel_outputs(runtime):
    for name in OUTPUT_JOBS:
        job = runtime.jobs.pop(name, None)
        if job is not None:
            job.close()
            _record(runtime, _result(name, FAIL, "output test cancelled", {}))


def _needs_hardware(name):
    if SIM_bSensorsSimulated():
        return "%s is refused in simulation: it only makes sense on real hardware" % name
    return None


def _abort(runtime, name, data):
    """A real alert started during a job: stop it and clear any pending pulse (D5)."""
    _cancel_pulses(runtime)
    # The runtime owns the outputs while an alert is active; here we only drop what the test asked for.
    return _result(name, FAIL, "aborted by a real alert", data)


def _runtime_refused(name, runtime):
    if runtime.alr.active:
        return "a real alert is active: the test cannot drive the outputs"
    return None


def _cancel_pulses(runtime):
    """Drop any pending manual pulse so a job owns the output alone (D5)."""
    for output in ("buzzer", "led"):
        runtime.pulses.pop(output, None)


# --------------------------------------------------------------------------- outputs

def buzzer_pulse(runtime, params):
    """Buzzer pulse of at most 2 s through the existing runtime pulse rule (D5)."""
    name = "buzzer_pulse"
    duration = int(params.get("duration_ms", 300))
    if not 1 <= duration <= MAX_PULSE_MS:
        return _refused(name, "duration_ms must be between 1 and %d" % MAX_PULSE_MS)
    reason = _needs_hardware(name) or _runtime_refused(name, runtime)
    if reason:
        return _refused(name, reason)

    _cancel_pulses(runtime)
    runtime.pulses["buzzer"] = getattr(runtime, "now_ms", 0) + duration
    on_ms = None
    for _ in range(MAX_STEPS):
        now = yield
        if runtime.alr.active:
            _cancel_pulses(runtime)
            return _result(name, FAIL, "aborted by a real alert", {})
        if on_ms is None and runtime.buzzer == 1:
            on_ms = now
        elif on_ms is not None and runtime.buzzer == 0:
            held = now - on_ms
            status = PASS if 0 < held <= duration + 200 else FAIL
            return _result(name, status, "buzzer went on and off again",
                           {"requested_ms": duration, "on_ms": on_ms, "held_ms": held})
    return _result(name, FAIL, "the buzzer never went on or never came back off", {})


def led_pulse(runtime, params):
    """LED pulse of at most 2 s through the existing runtime pulse rule (D5)."""
    name = "led_pulse"
    duration = int(params.get("duration_ms", 300))
    if not 1 <= duration <= MAX_PULSE_MS:
        return _refused(name, "duration_ms must be between 1 and %d" % MAX_PULSE_MS)
    reason = _needs_hardware(name)
    if reason:
        return _refused(name, reason)

    _cancel_pulses(runtime)
    runtime.pulses["led"] = getattr(runtime, "now_ms", 0) + duration
    on_ms = None
    for _ in range(MAX_STEPS):
        now = yield
        if runtime.alr.active:
            _cancel_pulses(runtime)
            return _result(name, FAIL, "aborted by a real alert", {})
        if on_ms is None and runtime.led == 1:
            on_ms = now
        elif on_ms is not None and runtime.led == 0:
            held = now - on_ms
            status = PASS if 0 < held <= duration + 200 else FAIL
            return _result(name, status, "LED went on and off again",
                           {"requested_ms": duration, "on_ms": on_ms, "held_ms": held})
    return _result(name, FAIL, "the LED never went on or never came back off", {})


def buzzer_vibration(runtime, params):
    """Buzzer off / on for 2 s / off, counting vibration edges in each phase (D5).

    This is the test that measures whether the buzzer's own vibration reaches the sensor: the
    three raw counts are returned so they can be compared on a Pi.
    """
    name = "buzzer_vibration"
    reason = _needs_hardware(name) or _runtime_refused(name, runtime)
    if reason:
        return _refused(name, reason)
    seconds = int(params.get("on_seconds", 2))
    if not 1 <= seconds <= MAX_PULSE_MS // 1000:
        return _refused(name, "on_seconds must be between 1 and %d" % (MAX_PULSE_MS // 1000))

    counts = {"off_before": 0, "on": 0, "off_after": 0}
    for _ in range(MAX_STEPS):
        now = yield
        if runtime.alr.active:
            _cancel_pulses(runtime)
            return _result(name, FAIL, "aborted by a real alert", {"counts": counts})
        counts["off_before"] += _step_edges(runtime)
        if runtime.buzzer != 0:
            return _result(name, FAIL, "the buzzer was already on before the test", {"counts": counts})
        runtime.pulses["buzzer"] = now + seconds * 1000
        on_started = now
        break

    for _ in range(MAX_STEPS):
        now = yield
        if runtime.alr.active:
            return _abort(runtime, name, {"counts": counts})
        counts["on"] += _step_edges(runtime)
        if now - on_started >= seconds * 1000:
            break

    for _ in range(MAX_STEPS):
        now = yield
        if runtime.alr.active:
            return _abort(runtime, name, {"counts": counts})
        counts["off_after"] += _step_edges(runtime)
        if runtime.buzzer == 0 and now - (on_started + seconds * 1000) >= 2000:
            return _result(name, PASS, "three phases counted", {
                "edges_off_before": counts["off_before"],
                "edges_on": counts["on"],
                "edges_off_after": counts["off_after"],
                "on_seconds": seconds,
            })
    return _result(name, FAIL, "the buzzer never came back off", {"counts": counts})


# --------------------------------------------------------------------------- sensors

def ultrasonic_burst(runtime, params):
    """N reads (10-100), one per runtime step, with the raw values (D5)."""
    name = "ultrasonic_burst"
    reason = _needs_hardware(name)
    if reason:
        return _refused(name, reason)
    count = int(params.get("reads", 20))
    if not 10 <= count <= BURST_READS_MAX:
        return _refused(name, "reads must be between 10 and %d" % BURST_READS_MAX)

    values = []
    statuses = []
    read_ms = []
    started = None
    for _ in range(MAX_STEPS):
        now = yield
        if runtime.alr.active:
            return _abort(runtime, name, {"reads": len(values)})
        if started is None:
            started = now
        values.append(RTE_u16ReadDistanceCm())
        statuses.append(RTE_u8GetDistanceReadStatus())
        read_ms.append(now - started)
        if len(values) >= count:
            break

    valid = [v for v, s in zip(values, statuses) if s == RTE_READ_VALID]
    faults = sum(1 for s in statuses if s == RTE_READ_FAULT)
    data = {
        "reads": len(values),
        "values_cm": values,
        "statuses": statuses,
        "valid": len(valid),
        "no_target": len(values) - len(valid) - faults,
        "faults": faults,
        "min_cm": min(valid) if valid else None,
        "max_cm": max(valid) if valid else None,
        "mean_cm": round(statistics.fmean(valid), 1) if valid else None,
        "stdev_cm": round(statistics.pstdev(valid), 1) if len(valid) > 1 else 0.0,
        "read_ms": read_ms,
        "read_time_ms": read_ms[-1] if read_ms else 0,
    }
    status = PASS if valid and data["stdev_cm"] <= 3.0 else FAIL
    detail = "%d valid reads, stdev %.1f cm" % (len(valid), data["stdev_cm"]) if valid else "no valid read"
    return _result(name, status, detail, data)


def vibration_watch(runtime, params):
    """Edges per second for T seconds, with the raw level at each sample (D5)."""
    name = "vibration_watch"
    reason = _needs_hardware(name)
    if reason:
        return _refused(name, reason)
    seconds = int(params.get("seconds", 10))
    if not 1 <= seconds <= WATCH_SECONDS_MAX:
        return _refused(name, "seconds must be between 1 and %d" % WATCH_SECONDS_MAX)

    per_second = []
    levels = []
    total = 0
    current = 0
    started = None
    for _ in range(MAX_STEPS):
        now = yield
        if runtime.alr.active:
            return _abort(runtime, name, {"seconds": len(per_second), "edges_total": total})
        if started is None:
            started = now
            levels.append(RTE_u8GetVibrationState())
            continue                      # the edge read at the start instant belongs to the previous second
        edges = _step_edges(runtime)
        total += edges
        current += edges
        levels.append(RTE_u8GetVibrationState())
        if now - started >= 1000:
            per_second.append(current)
            current = 0
            started = now
            if len(per_second) >= seconds:
                break

    data = {"seconds": len(per_second), "edges_per_second": per_second,
            "edges_total": total, "levels": levels}
    return _result(name, PASS if per_second else FAIL,
                   "%d edges in %d s" % (total, len(per_second)), data)


# --------------------------------------------------------------------------- radios

def _loopback(runtime, radio):
    name = radio + "_loopback"
    if not hasattr(runtime, "radio_test"):
        return _refused(name, "runtime not connected")
    yield
    if runtime.alr.active:
        return _abort(runtime, name, {})
    status, detail, data = runtime.radio_test(radio)
    return _result(name, status, detail, data)


def mesh_loopback(runtime, params):
    return _loopback(runtime, "mesh")


def zigbee_loopback(runtime, params):
    return _loopback(runtime, "zigbee")


JOBS = {
    "buzzer_pulse": buzzer_pulse,
    "led_pulse": led_pulse,
    "buzzer_vibration": buzzer_vibration,
    "ultrasonic_burst": ultrasonic_burst,
    "vibration_watch": vibration_watch,
    "mesh_loopback": mesh_loopback,
    "zigbee_loopback": zigbee_loopback,
}


def _record(runtime, result):
    """Keep a finished job result for the API, clear the test outputs and log it (D5)."""
    _cancel_pulses(runtime)
    if not runtime.alr.active:
        runtime.buzzer = 0
        runtime.led = 0
    if result["name"] == "demo":
        result["simulated"] = True
        result["outcome"] = "SIMULATED" if result["status"] == PASS else result["status"]
    if result["status"] == REFUSED:
        result["outcome"] = "BLOCKED"
    DIAG_vLog(("SIMULATED " if result.get("simulated") else "") + "test %s: %s (%s)" % (result["name"], result["status"], result["detail"]),
              "WARN" if result["status"] != "PASS" else "INFO", "jobs")
    runtime.job_results[result["name"]] = result
    return result


def start(runtime, name, params=None):
    """Create a job and run it until the runtime thread advances it (D5).

    Returns the result dict when the job finished at once (validation or refusal), otherwise the
    generator that the runtime thread drives one step at a time.
    """
    factory = JOBS.get(name)
    if factory is None:
        return _result(name, REFUSED, "unknown test job", {})
    gen = factory(runtime, params or {})
    try:
        next(gen)
    except StopIteration as stop:
        return _record(runtime, stop.value)
    return gen


def advance(gen, runtime, now_ms):
    """Advance one runtime step; returns the result dict when the job is finished."""
    try:
        gen.send(now_ms)
    except StopIteration as stop:
        return _record(runtime, stop.value)
    return None
