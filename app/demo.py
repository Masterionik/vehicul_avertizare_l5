"""SIMULATED five-step demonstration for the Simulation workspace.

A job is a generator advanced one step per runtime tick, so the demo follows the same rule as the
D5 test jobs. It only runs while the sensors are simulated: it injects values through the sim layer
and reads what the runtime produced, never through a direct sensor read (that would steal the edges
from the impact rule). A real alert that starts during the demo aborts it, and the outputs go off
when the demo ends.
"""

import time


from rte.sim_support import gpio_disabled, SIM_bInjectVibrationEdges, SIM_bSensorsSimulated, SIM_bSetDistanceCm

from .jobs import FAIL, JOBS, PASS, REFUSED, _record, _result

CLEAR_CM = 300
TICKS_PER_STEP = 24                       # runtime ticks per step: PRX needs 3 samples, IMP holds 2 s
DEMO_STEPS = [
    {"step": "approach", "distance_cm": 120, "expect_level": 1},
    {"step": "warning", "distance_cm": 80, "expect_level": 2},
    {"step": "danger", "distance_cm": 30, "expect_level": 3},
    {"step": "impact", "edges": 6, "expect_level": 4},
    {"step": "clear", "distance_cm": CLEAR_CM, "expect_level": 0},
]

state = {"running": False, "steps": [], "summary": "", "started_at": None}


def demo(runtime, params):
    """Run the five steps, one per few ticks, recording each with its time and result."""
    name = "demo"
    if not SIM_bSensorsSimulated() or gpio_disabled():
        return _refused(name, "the demo only runs while the sensors are simulated")

    previous_remote = runtime.alr.last_remote
    if runtime.alr.remote_level(runtime.now_ms):
        return _refused(name, "remote alert active")
    state["running"] = True
    state["steps"] = []
    state["summary"] = ""
    state["started_at"] = round(time.time(), 3)

    for spec in DEMO_STEPS:
        applied = (SIM_bSetDistanceCm(spec["distance_cm"]) if spec.get("distance_cm") is not None
                   else SIM_bInjectVibrationEdges(spec["edges"]))
        if not applied:
            state["running"] = False
            return _result(name, FAIL, "%s: injection refused" % spec["step"], snapshot())

        declared = runtime.imp.total
        for _ in range(TICKS_PER_STEP):
            yield
            if runtime.alr.last_remote is not previous_remote:
                state["running"] = False
                return _result(name, FAIL, "aborted by a remote alert", snapshot())

        level = 4 if (runtime.impact or runtime.imp.total > declared) else runtime.level
        valid = spec["step"] != "clear" or runtime.distance_cm == spec["distance_cm"]
        state["steps"].append({
            "step": spec["step"],
            "time": round(time.time(), 3),
            "result": PASS if valid and level == spec["expect_level"] else FAIL,
            "detail": "level %d expected %d" % (level, spec["expect_level"]),
            "observed": runtime.distance_cm,
        })

    state["running"] = False
    passed = sum(1 for s in state["steps"] if s["result"] == PASS)
    state["summary"] = "%d/%d steps passed" % (passed, len(DEMO_STEPS))
    return _result(name, PASS if passed == len(DEMO_STEPS) else FAIL,
                    state["summary"], snapshot())


def stop(runtime):
    """Stop the demo now: the generator is dropped and the outputs go off."""
    if not state["running"]:
        return _refused("demo", "the demo is not running")
    state["running"] = False
    runtime.jobs.pop("demo", None)
    return _record(runtime, _result("demo", FAIL, "stopped by the user", snapshot()))


def reset(runtime):
    """Drop the running generator and clear only the current presentation."""
    if state["running"]:
        stop(runtime)
    state.update(running=False, steps=[], summary="", started_at=None)


def status():
    return {"running": state["running"], "started_at": state["started_at"],
            "steps": list(state["steps"]), "summary": state["summary"]}


def snapshot():
    return status()


JOBS["demo"] = demo
