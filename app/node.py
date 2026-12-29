"""NODE: the runtime step, called every 100 ms by ONE background thread (started from web/apps.py).

``NODE_vStep`` runs PRX -> IMP -> ALR -> RPT once. ``NODE_vStart`` / ``NODE_vStop`` manage the single
runtime thread and the RTE lifecycle; the thread forces buzzer and LED off when it stops, also after
an unexpected error. Web views read ``NODE_tGetStatus`` / ``NODE_lGetEvents`` and never touch hardware.
"""

import queue
import threading
import time
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor

from rte.sim_support import (SIM_bSensorsSimulated, gpio_disabled, maintain_links,
                             reset_simulated_inputs, simulated_roundtrip)

import diag

from rte import (RTE_DISTANCE_INVALID, RTE_tLastMeasurement, RTE_tPinLevels,
                 RTE_u8GetDistanceReadStatus, RTE_u8GetTick60s, RTE_u8GetTick100ms,
                 RTE_u8GetVibrationState, RTE_u16GetVibrationEdges, RTE_u16ReadDistanceCm, RTE_vDeinit, RTE_vInit,
                 RTE_tModeState, RTE_vSetMode, RTE_vWriteAlertLevel, RTE_vWriteDistanceCm,
                 RTE_vWriteImpact, RTE_vWriteRemoteAlertLevel)

from . import demo
from .alr import ALR_vShutdown, ALR_vStep, AlertManager
from .imp import IMP, IMP_vStep
from .jobs import JOBS, advance as JOBS_vAdvance, cancel_outputs, start as JOBS_tStart
from .names import APP_node_name
from .prx import PRX, PRX_STALE_MS, PRX_vStep
from .rpt import RPT

NODE_STEP_S = 0.1
NODE_EVENTS_MAX = 100
NODE_PULSE_MAX_MS = 2000

_lock = threading.RLock()
_lifecycle = threading.RLock()
_commands = queue.Queue()
_shutdown_hooks = []


def on_shutdown(callback):
    if callback not in _shutdown_hooks:
        _shutdown_hooks.append(callback)


def execute(fn, *args, **kwargs):
    """Submit one operation to the owner. Stop cannot overtake an accepted request."""
    if threading.current_thread() is _thread:
        return fn(*args, **kwargs)
    with _lifecycle:
        if not NODE_bIsRunning() or _stop.is_set():
            raise RuntimeError("runtime stopped")
        future = Future()
        _commands.put((future, fn, args, kwargs))
        try:
            return future.result(timeout=16)
        finally:
            future.cancel()


def _dispatch():
    try:
        future, fn, args, kwargs = _commands.get_nowait()
    except queue.Empty:
        return
    if future.set_running_or_notify_cancel():
        try:
            future.set_result(fn(*args, **kwargs))
        except Exception as exc:
            future.set_exception(exc)



_thread = None
_stop = threading.Event()


class NodeRuntime:
    """All application state of the node; one instance is used by the runtime thread."""

    def __init__(self):
        self.prx = PRX()
        self.imp = IMP()
        self.alr = AlertManager()
        self.rpt = RPT()
        self.events = deque(maxlen=NODE_EVENTS_MAX)
        self.last_report = None
        self.distance_cm = RTE_DISTANCE_INVALID
        self.level = 0
        self.impact = 0
        self.buzzer = 0
        self.led = 0
        self.green_led = 0
        self.now_ms = _now_ms()
        self.sample_ms = None
        self.vibration = None
        self.pattern = "OFF"
        self.test_id = 0
        self.started = time.monotonic()
        self.steps = 0
        self._fault_prev = False
        self.last_rx_ms = {}                # radio -> last packet received (ms), for the dashboard age
        self.pulses = {}                 # output name -> end time (ms) of a manual test pulse
        self._bucket_edges = 0            # D3 vibration bucket: edges counted in the current second
        self._bucket_started_ms = 0
        self._edges_seen = 0
        self.jobs = {}                    # D5: job name -> generator advanced by the runtime thread
        self.job_results = {}             # D5: last result of each test job

    def radio_test(self, radio):
        key = "meshtastic" if radio == "mesh" else radio
        state = RTE_tModeState()["subsystems"][key]
        if state["state"] != "simulated":
            return "BLOCKED", "Separate physical peer test required", state
        self.test_id += 2
        ok = simulated_roundtrip(radio, self.test_id)
        return ("SIMULATED" if ok else "FAIL", "SIMULATED signed request and reply",
                {"message_id": self.test_id, "correlated": ok, "simulated": True})

    def log(self, text, level="INFO", *, physical_rx=False):
        """One event for the dashboard, and the same line as a real log record (D1)."""
        if physical_rx:
            text = "LoRa RF VERIFIED " + text
        elif not gpio_disabled() and RTE_tModeState()["subsystems"]["sensors"]["state"] == "simulated" and "SIMULATED" not in text:
            text = "SIMULATED " + text
        entry = diag.DIAG_vLog(text, level)
        self.events.append({"time": time.time(), "text": text})
        return entry

    def step(self, now_ms):
        self.now_ms = now_ms
        started = time.monotonic()
        self.step_edges = 0 if gpio_disabled() else RTE_u16GetVibrationEdges()
        for name, gen in list(self.jobs.items()):
            if JOBS_vAdvance(gen, self, now_ms) is not None:
                self.jobs.pop(name, None)
        old_level = self.level
        if not gpio_disabled():
            self.level = PRX_vStep(self.prx, now_ms)
            self.distance_cm = RTE_u16ReadDistanceCm()
            self.sample_ms = _now_ms()
            self.vibration = RTE_u8GetVibrationState()
        valid = self.distance_cm != RTE_DISTANCE_INVALID
        self.rpt.add_sample(self.distance_cm, self.level, valid)
        if self.level != old_level:
            self.log("level %d -> %d" % (old_level, self.level), "WARNING" if self.level else "INFO")
        if self.prx.fault and not self._fault_prev:
            self.rpt.add_fault()
            self.log("sensor fault", "WARNING")
        elif self._fault_prev and not self.prx.fault:
            self.log("sensor recovered")
        self._fault_prev = self.prx.fault

        if not gpio_disabled() and IMP_vStep(self.imp, now_ms, self.step_edges):
            self.rpt.add_impact()
            self.log("impact detected", "WARNING")
        self.impact = 1 if self.imp.active(now_ms) else 0

        def on_rx(radio, alert):
            self.last_rx_ms[radio] = now_ms
            self.rpt.add_rx(radio)
            self.log("remote alert via %s: %s kind %d level %d" % (
                radio, APP_node_name(alert["node"]), alert["kind"], alert["level"]),
                physical_rx=bool(alert.get("receiver")))

        if self.alr.active:                                 # a real alert always wins over a test pulse
            self.pulses.clear()
        self.pulses = {k: t for k, t in self.pulses.items() if now_ms < t}
        actions = ALR_vStep(self.alr, now_ms, self.level, self.impact, self.distance_cm,
                            on_rx=on_rx, on_tx=lambda radio, kind, level: self.rpt.add_tx(radio),
                            buzzer_min=1 if "buzzer" in self.pulses else 0,
                            led_min=1 if "led" in self.pulses else 0)
        self.buzzer, self.led = actions["buzzer"], actions["led"]
        self.green_led = actions["green_led"]
        if self.alr.active:
            self.pulses.clear()
        if gpio_disabled():
            self.buzzer = self.led = self.green_led = 0
            self.pattern = "DISABLED"
        elif self.impact:
            self.pattern = "IMPACT"
        elif self.level:
            self.pattern = f"PROXIMITY_{self.level}"
        elif self.alr.active:
            self.pattern = "REMOTE"
        else:
            self.pattern = "MANUAL" if self.pulses else "OFF"
        if not gpio_disabled():
            self._record_history(now_ms, valid)

        if RTE_u8GetTick60s():
            self.last_report = self.rpt.snapshot(reset=True)
            self.log("report: %d samples, max level %d, %d impacts" % (
                self.last_report["samples"], self.last_report["max_level"], self.last_report["impacts"]))
        self.steps += 1
        diag.DIAG_vRecordStepTime((time.monotonic() - started) * 1000.0)

    def _record_history(self, now_ms, valid):
        """Sensor history and pin snapshot (D3). Display only: it never changes level, buzzer or LED."""
        info = RTE_tLastMeasurement()
        source = "SIMULATED" if SIM_bSensorsSimulated() else "GPIO"
        diag.DIAG_vRecordSensor({
            "source": source,
            "distance_cm": self.distance_cm,
            "valid": 1 if valid else 0,
            "status": RTE_u8GetDistanceReadStatus(),
            "level": self.level,
            "echo_us": info["echo_us"],
            "measure_ms": info["measure_ms"],
        })
        diag.DIAG_vRecordPinSnapshot(RTE_tPinLevels())
        edges = self.imp.edges_total - self._edges_seen
        self._edges_seen = self.imp.edges_total
        if now_ms - self._bucket_started_ms >= diag.VIBRATION_BUCKET_S * 1000:
            diag.DIAG_vRecordVibration(self._bucket_edges, self.vibration, source=source)
            self._bucket_edges = 0
            self._bucket_started_ms = now_ms
        self._bucket_edges += edges


def _now_ms():
    return int(time.monotonic() * 1000)


_runtime = NodeRuntime()


def NODE_vStep(now_ms=None):
    """Run one application step (PRX, IMP, ALR, RPT). Called every 100 ms by the runtime thread."""
    with _lock:
        if threading.current_thread() is _thread and _stop.is_set():
            return
        _runtime.step(_now_ms() if now_ms is None else now_ms)


def _loop(stop):
    try:
        while not stop.is_set():
            _dispatch()
            if not stop.is_set() and RTE_u8GetTick100ms():
                try:
                    NODE_vStep()
                    maintain_links()
                except Exception as exc:                  # keep running, but never leave outputs on
                    NODE_vClearPulses()
                    with _lock:
                        _runtime.sample_ms = None
                    _runtime.log("step error: %s" % exc)
            stop.wait(0.01)
    finally:
        NODE_vClearPulses()


def NODE_vStart():
    global _thread, _runtime
    with _lifecycle:
        if NODE_bIsRunning():
            if _stop.is_set():
                raise RuntimeError("previous worker still stopping")
            return
        runtime = NodeRuntime()
        RTE_vInit()
        _runtime = runtime
        _stop.clear()
        _thread = threading.Thread(target=_loop, args=(_stop,), name="node-runtime", daemon=True)
        try:
            _thread.start()
        except Exception:
            _thread = None
            RTE_vDeinit()
            raise


def NODE_vStop():
    global _thread
    with _lifecycle:
        _stop.set()
        if _thread is not None:
            _thread.join(timeout=3)
            if _thread.is_alive():
                raise RuntimeError("runtime did not terminate")
            _thread = None
        try:
            for callback in _shutdown_hooks:
                callback()
        finally:
            try:
                RTE_vDeinit()
            finally:
                with _lock:
                    _runtime.green_led = _runtime.led = _runtime.buzzer = 0
                    _runtime.pattern = "OFF"


def transition(mode, confirm):
    # Hardware initialization and teardown stay off the Django request thread.
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="node-transition") as pool:
        return pool.submit(_transition, mode, confirm).result()


def _transition(mode, confirm):
    with _lifecycle:
        with _lock:
            error = _validation(mode, confirm)
            if error:
                return error
            _stop.set()
        NODE_vStop()
        result = NODE_tSwitchMode(mode, confirm)
        if result.get("ok") or result.get("rolled_back"):
            NODE_vStart()
        return result


def NODE_bIsRunning():
    return _thread is not None and _thread.is_alive()


def NODE_bRequestJob(name, params=None):
    """Ask the runtime thread to run one hardware test job (D5).

    Returns the result dict when the job is refused or finished at once, otherwise None: the job
    then advances one step per runtime tick and its result appears in ``NODE_tTestResults()``.
    """
    if name not in JOBS:
        return {"name": name, "status": "REFUSED", "detail": "unknown test job", "data": {}}
    with _lock:
        # One job at a time: the runtime thread advances a single generator.
        if _runtime.jobs:
            return {"name": name, "status": "REFUSED",
                    "detail": "another test job is running: %s" % sorted(_runtime.jobs)[0], "data": {}}
        _runtime.job_results.pop(name, None)
        _runtime.now_ms = _now_ms()
        outcome = JOBS_tStart(_runtime, name, params)
        if isinstance(outcome, dict):
            return outcome
        _runtime.jobs[name] = outcome
        return None


def NODE_tRuntime():
    """The runtime instance the background thread advances (needed by the demo stop path)."""
    return _runtime


def record_component(result):
    with _lock:
        _runtime.job_results[result["name"]] = dict(result)


def NODE_tTestResults():
    """Last result of each test job run by the runtime thread (D5)."""
    with _lock:
        return dict(_runtime.job_results)


def NODE_bRequestPulse(output, duration_ms, now_ms=None):
    """Ask the runtime thread to switch "buzzer" or "led" on for 1-2000 ms (manual test).

    Refused (False) for bad arguments or while a real alert is active. The output is switched by the
    runtime thread, so web views never touch the hardware.
    """
    if output not in ("buzzer", "led") or type(duration_ms) is not int or not 1 <= duration_ms <= NODE_PULSE_MAX_MS:
        return False
    with _lock:
        if gpio_disabled() or _runtime.alr.active:
            return False
        now = _now_ms() if now_ms is None else now_ms
        _runtime.pulses[output] = now + duration_ms
    return True


def NODE_vClearPulses():
    """Cancel manual test pulses and force buzzer and LED off (real alerts re-assert on the next step)."""
    with _lock:
        _runtime.pulses.clear()
        ALR_vShutdown()
        _runtime.green_led = _runtime.led = _runtime.buzzer = 0
        _runtime.pattern = "OFF"
        cancel_outputs(_runtime)


def reset_scenario(*, local_only=False):
    """Reset transient SIMULATED state between ticks without replacing the worker."""
    if threading.current_thread() is not _thread:
        return False
    with _lock:
        r = _runtime
        if r.jobs.keys() - {"demo"} or not reset_simulated_inputs(demo.CLEAR_CM, local_only=local_only):
            return False
        demo.reset(r)
        NODE_vClearPulses()
        if local_only:
            r.alr.reset_local()
        else:
            r.alr = AlertManager()
            RTE_vWriteRemoteAlertLevel(0)
        r.prx = PRX()
        r._fault_prev = False
        r.imp.reset_stimulus()
        r.step_edges = r.level = r.impact = 0
        # The next scheduled acquisition must establish a fresh range.
        r.sample_ms = r.vibration = None
        r.distance_cm = RTE_DISTANCE_INVALID
        RTE_vWriteDistanceCm(RTE_DISTANCE_INVALID)
        RTE_vWriteAlertLevel(0)
        RTE_vWriteImpact(0)
        r.log("SIMULATED scenario reset")
        return True


def NODE_bAlertActive():
    """True while a real alert is active (used to refuse manual buzzer/LED tests)."""
    return _runtime.alr.active


def NODE_tModeState():
    """Mode, its source and the per-subsystem state for the dashboard (D4)."""
    state = RTE_tModeState()
    state["runtime_running"] = NODE_bIsRunning()
    state["alert_active"] = NODE_bAlertActive()
    return state


def _validation(mode, confirm):
    if not confirm:
        return {"ok": False, "error": "confirm must be true"}
    value = str(mode).strip().lower()
    if value not in ("auto", "sim", "hw"):
        return {"ok": False, "error": "mode must be auto, sim or hw"}
    if NODE_bAlertActive():
        return {"ok": False, "error": "a real alert is active: clear it before switching mode"}


def NODE_tSwitchMode(mode, confirm=False):
    """Switch Sim/HW/Auto at runtime (D4). Refused while a real alert is active.

    The runtime must be stopped by the caller: the switch applies the new mode and reports the
    per-subsystem state. If the hardware cannot start, the previous mode is restored and the
    reason is returned. Not persistent: the boot mode stays ``MCD_SIMULATE``.
    """
    error = _validation(mode, confirm)
    if error:
        return error
    value = str(mode).strip().lower()
    if NODE_bIsRunning():
        return {"ok": False, "error": "the runtime must be stopped before switching mode"}
    before = RTE_tModeState()
    RTE_vSetMode(value)
    try:
        RTE_vInit()
    except Exception as exc:
        reason = str(exc)
        RTE_vSetMode(before["mode"] if before["source"] == "runtime" else None)
        try:
            RTE_vInit()
        except Exception as rollback:
            return {"ok": False, "error": "initialization and rollback failed: %s" % rollback,
                    "rolled_back": False}
        state = RTE_tModeState()
        return {"ok": False, "error": "hardware could not start: %s" % reason, "rolled_back": True,
                "previous": before["mode"], "mode": state["mode"], "source": state["source"],
                "subsystems": state["subsystems"]}
    state = RTE_tModeState()
    diag.DIAG_vLog("mode switch %s -> %s (%s)" % (before["mode"], state["mode"], state["source"]),
                   "INFO", "node")
    return {"ok": True, "previous": before["mode"], "mode": state["mode"], "source": state["source"],
            "subsystems": state["subsystems"]}


def NODE_tGetStatus():
    """Snapshot for the dashboard: distance, level, buzzer, LED, impact, fault, last remote alert, report."""
    with _lock:
        r = _runtime
        age = None if r.sample_ms is None else max(0, _now_ms() - r.sample_ms)
        if gpio_disabled():
            sensor = "DISABLED"
        elif age is None:
            sensor = "NO_DATA"
        elif age >= PRX_STALE_MS:
            sensor = "STALE"
        elif r.prx.fault:
            sensor = "FAULT"
        elif r.prx.no_target:
            sensor = "NO_TARGET"
        elif r.distance_cm == RTE_DISTANCE_INVALID:
            sensor = "NO_DATA"
        else:
            sensor = "VALID"
        return {
            "distance_cm": r.distance_cm if sensor == "VALID" else None,
            "sensor_status": sensor,
            "sample_age_ms": age,
            "vibration_state": r.vibration if age is not None and age < PRX_STALE_MS else None,
            "alert_pattern": r.pattern,
            "impact_min_edges": r.imp.min_edges,
            "level": r.level,
            "buzzer": r.buzzer,
            "led": r.led,
            "green_led": r.green_led,
            "impact": r.impact,
            "sensor_fault": r.prx.fault,
            "no_target": r.prx.no_target,
            "trend": dict(r.prx.trend),
            "remote_alerts": [dict(a) for a in r.alr.remote_alerts],
            "last_remote_alert": dict(r.alr.last_remote) if r.alr.last_remote else None,
            "report": r.last_report,
            "counters": r.rpt.snapshot(),
            "vibration_edges_total": r.imp.edges_total,
            "impacts_total": r.imp.total,
            "last_rx_ms": dict(r.last_rx_ms),
            "steps": r.steps,
            "uptime": int(time.monotonic() - r.started),
            "running": NODE_bIsRunning(),
        }


def NODE_lGetEvents():
    """Recent events, oldest first."""
    with _lock:
        return list(_runtime.events)
