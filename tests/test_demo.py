"""Tests for the demo job (Prompt 3, T18). Run with: python -m unittest tests.test_demo"""

import unittest

from app import demo, jobs
from app.node import NodeRuntime
from rte import (RTE_DISTANCE_INVALID, RTE_READ_NO_TARGET, RTE_READ_VALID,
                 RTE_u16GetVibrationEdges, RTE_u16ReadDistanceCm)


def advance_all(runtime, now_ms=0, ticks=400):
    """Advance the demo the way the runtime thread does: job first, then the rules."""
    gen = jobs.start(runtime, "demo", {})
    if isinstance(gen, dict):
        return gen
    runtime.jobs["demo"] = gen
    for _ in range(ticks):
        now_ms += 100
        runtime.step(now_ms)      # the real path: jobs advance first, then PRX, IMP, ALR
        result = runtime.job_results.get("demo")
        if result:
            return result
    return {"status": "TIMEOUT"}


class DemoTests(unittest.TestCase):
    def setUp(self):
        demo.state["running"] = False
        demo.state["steps"] = []
        demo.state["summary"] = ""

    def test_five_steps_and_summary(self):
        runtime = NodeRuntime()
        result = advance_all(runtime)
        self.assertEqual(result["status"], "PASS", result)
        steps = demo.status()["steps"]
        self.assertEqual([s["step"] for s in steps],
                         ["approach", "warning", "danger", "impact", "clear"], steps)
        self.assertTrue(all(s["result"] == "PASS" for s in steps), steps)
        self.assertEqual(result["detail"], "5/5 steps passed")
        self.assertTrue(150 < steps[-1]["observed"] <= 400)

    def test_refused_when_sensors_are_not_simulated(self):
        runtime = NodeRuntime()
        if demo.SIM_bSensorsSimulated():
            self.skipTest("sensors are simulated in this run")
        result = jobs.start(runtime, "demo", {})
        self.assertEqual(result["status"], "REFUSED", result)
        self.assertEqual(demo.status()["steps"], [])

    def test_remote_alert_aborts_the_demo(self):
        runtime = NodeRuntime()
        gen = jobs.start(runtime, "demo", {})
        if isinstance(gen, dict):
            self.skipTest("sensors are not simulated in this run")
        runtime.jobs["demo"] = gen
        next(gen)                                   # first step injected
        runtime.alr.last_remote = {"level": 3, "radio": "zigbee"}
        result = jobs.advance(gen, runtime, 100)
        self.assertEqual(result["status"], "FAIL", result)
        self.assertIn("aborted", result["detail"])
        self.assertFalse(demo.status()["running"])

    def test_expired_radio_history_does_not_block_local_demo(self):
        runtime = NodeRuntime()
        runtime.alr.on_remote(0, dict(node=42, level=2, distance_cm=60, kind=1), "mesh")
        runtime.now_ms = 20000
        result = advance_all(runtime, runtime.now_ms)
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(runtime.alr.last_remote["node"], 42)

    def test_stop_turns_outputs_off(self):
        runtime = NodeRuntime()
        gen = jobs.start(runtime, "demo", {})
        if isinstance(gen, dict):
            self.skipTest("sensors are not simulated in this run")
        runtime.jobs["demo"] = gen
        next(gen)
        runtime.buzzer = 1
        result = demo.stop(runtime)
        self.assertEqual(result["status"], "FAIL", result)
        self.assertEqual(runtime.buzzer, 0)
        self.assertEqual(runtime.led, 0)

    def test_the_demo_does_not_read_the_sensor_itself(self):
        # Reading the sensor would steal the vibration edges from the impact rule.
        with open("app/demo.py", encoding="utf-8") as handle:
            source = handle.read()
        for forbidden in ("RTE_u16ReadDistanceCm", "RTE_u16GetVibrationEdges"):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
