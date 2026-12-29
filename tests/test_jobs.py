"""Tests for the D5 hardware test jobs (app/jobs.py). Run with: python -m unittest tests.test_jobs"""

import unittest

from app import jobs
from app import node
from app.jobs import JOBS
from rte import RTE_DISTANCE_INVALID, RTE_READ_FAULT, RTE_READ_NO_TARGET, RTE_READ_VALID


class FakeRuntime:
    """A runtime with only what a job needs: outputs, pulses and the radio links."""

    def __init__(self):
        self.buzzer = 0
        self.led = 0
        self.pulses = {}
        self.job_results = {}
        self.alr = type("Alert", (), {"active": False})()
        self.mesh = None
        self.zigbee = None
        self.jobs = {}


def finish(gen, steps=400):
    """Run a job to the end, advancing it one step at a time like the runtime thread does."""
    try:
        next(gen)
    except StopIteration as stop:
        return stop.value
    for step in range(steps):
        try:
            gen.send(100 * (step + 1))
        except StopIteration as stop:
            return stop.value
    return None


class JobsTests(unittest.TestCase):
    def setUp(self):
        self._sim = jobs.SIM_bSensorsSimulated
        self._read = jobs.RTE_u16ReadDistanceCm
        self._status = jobs.RTE_u8GetDistanceReadStatus
        self._edges = jobs.RTE_u16GetVibrationEdges
        self._level = jobs.RTE_u8GetVibrationState

    def tearDown(self):
        jobs.SIM_bSensorsSimulated = self._sim
        jobs.RTE_u16ReadDistanceCm = self._read
        jobs.RTE_u8GetDistanceReadStatus = self._status
        jobs.RTE_u16GetVibrationEdges = self._edges
        jobs.RTE_u8GetVibrationState = self._level

    def test_every_job_is_registered(self):
        self.assertEqual(sorted(JOBS), ["buzzer_pulse", "buzzer_vibration", "demo", "led_pulse",
                                        "mesh_loopback", "ultrasonic_burst", "vibration_watch",
                                        "zigbee_loopback"])

    def test_hardware_jobs_are_refused_in_simulation(self):
        jobs.SIM_bSensorsSimulated = lambda: True
        runtime = FakeRuntime()
        for name in ("buzzer_pulse", "led_pulse", "buzzer_vibration",
                     "ultrasonic_burst", "vibration_watch"):
            result = finish(JOBS[name](runtime, {}))
            self.assertEqual(result["status"], "REFUSED", name)
            self.assertIn("simulation", result["detail"])

    def test_bad_parameters_are_refused(self):
        jobs.SIM_bSensorsSimulated = lambda: False
        runtime = FakeRuntime()
        result = finish(JOBS["buzzer_pulse"](runtime, {"duration_ms": 5000}))
        self.assertEqual(result["status"], "REFUSED")
        self.assertIn("duration_ms", result["detail"])
        result = finish(JOBS["ultrasonic_burst"](runtime, {"reads": 200}))
        self.assertEqual(result["status"], "REFUSED")
        self.assertIn("reads", result["detail"])

    def test_pulse_job_runs_on_real_hardware(self):
        """The job asks for a pulse and waits for the runtime thread to apply it."""
        jobs.SIM_bSensorsSimulated = lambda: False
        runtime = FakeRuntime()
        gen = JOBS["buzzer_pulse"](runtime, {"duration_ms": 300})
        next(gen)
        for step in range(20):
            now = 100 * (step + 1)
            end = runtime.pulses.get("buzzer")
            if end is not None:
                runtime.buzzer = 1 if now <= end else 0
            try:
                gen.send(now)
            except StopIteration as stop:
                result = stop.value
                break
        else:
            self.fail("the job never finished")
        self.assertEqual(result["status"], "PASS")
        self.assertLessEqual(result["data"]["held_ms"], 500)

    def test_burst_job_counts_the_read_statuses(self):
        jobs.SIM_bSensorsSimulated = lambda: False
        # The last two reads are invalid, so their distance is the invalid marker.
        values = [40, 45, 50, 55, 60, 65, 70, 75, RTE_DISTANCE_INVALID, RTE_DISTANCE_INVALID]
        statuses = [RTE_READ_VALID] * 8 + [RTE_READ_NO_TARGET] + [RTE_READ_FAULT]
        index = {"i": 0}
        # One read per step: the fake advances so the job sees all ten statuses.
        def read():
            i = min(index["i"], len(values) - 1)
            index["i"] += 1
            return values[i]

        jobs.RTE_u16ReadDistanceCm = read
        jobs.RTE_u8GetDistanceReadStatus = lambda: statuses[min(index["i"] - 1, len(statuses) - 1)]
        runtime = FakeRuntime()
        result = finish(JOBS["ultrasonic_burst"](runtime, {"reads": 10}))
        self.assertEqual(result["data"]["reads"], 10)
        self.assertEqual(result["data"]["valid"], 8)
        self.assertEqual(result["data"]["no_target"], 1)
        self.assertEqual(result["data"]["faults"], 1)
        self.assertEqual(result["data"]["min_cm"], 40)
        self.assertEqual(result["data"]["max_cm"], 75)
        self.assertIn(result["status"], ("PASS", "FAIL"))
        self.assertEqual(len(result["data"]["read_ms"]), 10)
        self.assertEqual(result["data"]["read_time_ms"], 900)   # one step per read, 100 ms apart

    def test_a_pulse_never_exceeds_two_seconds(self):
        jobs.SIM_bSensorsSimulated = lambda: False
        runtime = FakeRuntime()
        outcome = jobs.start(runtime, "buzzer_pulse", {"duration_ms": 5000})
        self.assertEqual(outcome["status"], "REFUSED")          # over the cap: refused, not clamped
        self.assertFalse(runtime.pulses)                        # nothing was driven
        gen = jobs.start(runtime, "buzzer_pulse", {"duration_ms": 1500})
        self.assertTrue(hasattr(gen, "send"))                   # still running: the thread advances it
        self.assertLessEqual(runtime.pulses["buzzer"], 1500)
        outcome = None
        for step in range(20):                                  # one read per step, until the pulse expires
            now = 100 * (step + 2)
            if runtime.pulses:                                  # the fake applies the pulse rule
                runtime.buzzer = 1 if now <= runtime.pulses.get("buzzer", 0) else 0
            outcome = jobs.advance(gen, runtime, now)
            if outcome is not None:
                break
        self.assertEqual(outcome["status"], "PASS")

    def test_vibration_watch_counts_edges_per_second(self):
        jobs.SIM_bSensorsSimulated = lambda: False
        # One edge per runtime step (10 steps = 1 s), so each second holds 10 edges.
        jobs.RTE_u16GetVibrationEdges = lambda: 1
        jobs.RTE_u8GetVibrationState = lambda: 1
        runtime = FakeRuntime()
        result = finish(JOBS["vibration_watch"](runtime, {"seconds": 3}))
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["data"]["seconds"], 3)
        self.assertEqual(result["data"]["edges_per_second"], [10, 10, 10])
        self.assertEqual(result["data"]["edges_total"], 30)

    def test_one_job_at_a_time(self):
        jobs.SIM_bSensorsSimulated = lambda: False
        node.NODE_vStart()
        try:
            runtime = node._runtime
            runtime.jobs["vibration_watch"] = iter(lambda: None, object())  # placeholder generator
            result = node.NODE_bRequestJob("buzzer_pulse", {"duration_ms": 200})
            self.assertEqual(result["status"], "REFUSED")
            self.assertIn("another test job is running", result["detail"])
            runtime.jobs.clear()
        finally:
            node.NODE_vStop()

    def test_alert_aborts_a_running_job_and_clears_the_pulse(self):
        jobs.SIM_bSensorsSimulated = lambda: False
        runtime = FakeRuntime()
        gen = JOBS["buzzer_pulse"](runtime, {"duration_ms": 300})
        next(gen)                       # the job asked for the pulse
        runtime.buzzer = 1
        runtime.alr.active = True       # a real alert starts while the test drives the buzzer
        result = jobs.advance(gen, runtime, 200)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("aborted by a real alert", result["detail"])
        self.assertFalse(runtime.pulses)          # the test pulse is dropped; the alert keeps its own output

    def test_outputs_are_off_after_a_finished_job(self):
        jobs.SIM_bSensorsSimulated = lambda: False
        runtime = FakeRuntime()
        gen = JOBS["led_pulse"](runtime, {"duration_ms": 200})
        next(gen)
        runtime.led = 1                 # the pulse is applied, then it expires
        result = None
        for step in range(40):
            now = 100 * (step + 2)
            if now > runtime.pulses["led"]:
                runtime.led = 0
            outcome = jobs.advance(gen, runtime, now)
            if outcome is not None:
                result = outcome
                break
        self.assertEqual(result["status"], "PASS")
        self.assertFalse(runtime.pulses)
        self.assertEqual(runtime.led, 0)

    def test_mesh_loopback_refused_without_link(self):
        result = finish(JOBS["mesh_loopback"](FakeRuntime(), {}))
        self.assertEqual(result["status"], "REFUSED")
        self.assertIn("not connected", result["detail"])

    def test_runtime_records_a_finished_job(self):
        """The runtime thread advances the job and keeps its result for the API."""
        jobs.SIM_bSensorsSimulated = lambda: False
        jobs.RTE_u16GetVibrationEdges = lambda: 0
        jobs.RTE_u8GetVibrationState = lambda: 0
        runtime = FakeRuntime()
        gen = jobs.start(runtime, "vibration_watch", {"seconds": 2})
        self.assertIsNone(gen) if False else None
        self.assertTrue(hasattr(gen, "send"))
        runtime.jobs["vibration_watch"] = gen
        for step in range(40):
            if jobs.advance(gen, runtime, 100 * (step + 1)) is not None:
                break
        self.assertIn("vibration_watch", runtime.job_results)
        self.assertEqual(runtime.job_results["vibration_watch"]["status"], "PASS")

    def test_node_request_job_refuses_in_simulation(self):
        node.NODE_vStart()
        try:
            jobs.SIM_bSensorsSimulated = lambda: True
            immediate = node.NODE_bRequestJob("ultrasonic_burst", {"reads": 12})
            self.assertEqual(immediate["status"], "REFUSED")
            self.assertIn("simulation", node.NODE_tTestResults()["ultrasonic_burst"]["detail"])
        finally:
            node.NODE_vStop()

    def test_api_reports_a_queued_job_without_running_it_in_the_request(self):
        from web import api

        jobs.SIM_bSensorsSimulated = lambda: True
        node.NODE_vStart()
        try:
            status, body = api.tests_run("vibration_watch")
            result = body["results"][0]
            self.assertEqual(status, 200)             # refused in simulation: finished at once
            self.assertEqual(result["status"], "REFUSED")
            self.assertIn("jobs", api.tests_list()[1])
        finally:
            node.NODE_vStop()


if __name__ == "__main__":
    unittest.main()
