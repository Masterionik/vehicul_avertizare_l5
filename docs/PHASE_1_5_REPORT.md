# Phase 1.5 report · 28 December 2026

**Software ready for Phase 2 against the SIMULATED interface. Physical acceptance BLOCKED.** The breadboard is with a teammate. No physical GPIO output, RF test, serial reconnection, service change or deployment was performed. Phase 2 has not started.

## Scope

Branch `feature/avs-finalization` began this phase at `58a2226`. Software commit `da76f68` retains the public L5 RTE, scheduler, IOC channels, sensor thresholds, diagnostics, signed packet format, Phase 1 ownership and command queue. It reuses existing views, simulation controls, job results and dual radio support. The [Phase 1 report](PHASE_1_REPORT.md) remains the reference for USB trials and host package findings.

| Area | Changes and decisions |
| --- | --- |
| GPIO | Derive diagnostic rows from configured pins, validate conflicts before chip access and skip unused VIB2. Preserve one LED |
| Acquisition | Correct the optional falling-edge wait, reset measurement metadata on deinitialization and restart confirmation after a fault or 500 ms gap |
| Application | Share vibration counts with diagnostics, allow a configurable edge minimum and give impact priority over local proximity, remote holds and tests. Renew beeps after remote expiry |
| Outputs | Cancel pending actuator jobs on all-off, reset commanded states and attempt both shutdown writes. Pattern timing remains scheduler-driven |
| Isolation | Allow separate GPIO and application radio simulation. Reject simulated remote actuation on real GPIO and block physical Zigbee sends alongside the existing mesh gate |
| Hardware Lab | Expose freshness, pattern, source, vibration, threshold and pin metadata. Preserve history provenance. Remove misleading zero markers and clear highlights. Use a valid 300 cm demo recovery |

## Verification

| SIMULATED run | Discovered | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: |
| MCD | 79 | 75 | 0 | 4 |
| RTE | 81 | 81 | 0 | 0 |
| Full Django suite, including both above | 502 | 497 | 0 | 5 |

Django check found zero issues. Seven dashboard priority assertions passed. The full suite includes 17 additional tests. Four physical smoke tests and one real-sensor demo case were skipped. Verification used the existing working tree including prior unstaged edits to the UI and tests. Only the new schema assertions were staged in tests/test_web.py. The prior PIANO.md edits remain unstaged.

- [Commands, versions, exit status and skips](evidence/phase1_5/tests.txt) and [selected verbose results](evidence/phase1_5/regressions.txt) came from the final suite. The temporary Node wrapper used the Phase 1 procedure.
- [Probe input](evidence/phase1_5/probe.txt) and [recorded output](evidence/phase1_5/runtime.txt) exercise the live SIMULATED worker through the Python API. After the [environment setup](HARDWARE_INTEGRATION.md), run `python < docs/evidence/phase1_5/probe.txt`. It observed pulse expiry, no target, recovery, impact flashing and stopped outputs. The development key warning appeared on stderr. No peer delivery is claimed.
- Eight Mermaid diagrams are in the integration, pin and state documents. No local Mermaid renderer was available. No browser capture was repeated.

## Handoff

Use the [API contract](API_CONTRACT.md#phase-15-hardware-lab-additions) and [integration commands](HARDWARE_INTEGRATION.md) for software work. Review the [proposed pin map](GPIO_PIN_MAPPING.md) and [state machines](ALERT_STATE_MACHINES.md) before the [physical checklist](BREADBOARD_ACCEPTANCE_CHECKLIST.md).

Models, pin order, voltage protection, number of fitted sensors, actual output states, ranging accuracy, trigger spacing, kernel edge timing and service shutdown remain unverified. A quiet input cannot prove a vibration module is present. The 500 ms freshness limit is a software choice of five nominal steps. Measure jitter and pulse duration on the Pi. Keep physical RF blocked because [band variants are unknown and primary channel metadata differs](HARDWARE_INVENTORY.md). No second Zigbee peer is available.
