# Requirements and evidence

PASS is scoped to the method in the row. The [Phase 3D report](PHASE_3D_REPORT.md) records the software runs.

| ID | Requirement and implementation | Method | Result | Evidence |
| --- | --- | --- | --- | --- |
| L2-01 | Warning-only use cases and operating profiles | Design review | PASS | [Walkthrough](FINAL_DEMO_SCRIPT.md) |
| L3-01 | Layer boundaries and single owner in app/node.py | Automated import and ownership tests | PASS | tests/test_layers.py, tests/test_ownership.py |
| L4-01 | Drivers and channel assignment in mcd and ioc | Software and mocked drivers | PASS | python -m mcd.test |
| L4-02 | Actual divider, sensor range and physical outputs | Meter and Pi bench checks | BLOCKED | [Acceptance record](BREADBOARD_ACCEPTANCE_CHECKLIST.md) |
| L5-01 | 26 public functions and matching tables | Unit and documentation tests | PASS | rte/test.py and [tables](rte_api.md) |
| L6-01 | Proximity, impact, expiry and CLEAR in app/prx.py, imp.py and alr.py | Automated and SIMULATED tests | PASS | tests/test_app.py, tests/test_phase3d.py |
| INT-01 | Physical private broadcast and signed alerts both directions | Independent receiver callbacks | PASS in Phase 3C | [Prior evidence](PHASE_3C_REPORT.md) |
| INT-02 | Direct addressing | Physical | FAIL in Phase 3C | NO_CHANNEL in both directions |
| INT-03 | Session limits, cancellation and signed sample | Mocked endpoints | PASS | tests/test_phase3d.py |
| INT-04 | Current simulated sensor event over physical RF | Supervised hybrid trial | NOT RUN | [Protocol](HYBRID_DEMONSTRATION.md) |
| INT-05 | Zigbee peer delivery | Physical | BLOCKED | Only one XBee |
| UI-01 | Driver states, engineering navigation and dimensions | SIMULATED Firefox | PASS | [Captures](screenshots/phase3d/) |

## Hardware architecture

```mermaid
flowchart LR
  Pi[Pi 5] -->|BCM23| US[HC-SR04]
  US -->|ECHO through divider| Echo[BCM24] --> Pi
  V[SW-420] -->|BCM22 and optional 25| Pi
  Pi -->|BCM18| Buzzer
  Pi -->|BCM20 and resistor| RedLED
  Pi -->|BCM21 and resistor| GreenLED
  Pi <--> X[USB XBee3]
  Pi <--> A[USB XIAO]
  Pi <--> B[USB Wireless Paper]
  A <-->|LoRa Meshtastic| B
```

## Software architecture

```mermaid
flowchart TD
  Web[Django views] -->|Requests| Owner[Node runtime]
  Owner --> App[PRX IMP ALR RPT]
  App --> RTE
  RTE --> IOC --> MCD
  RTE --> SDC --> MCD
  RTE --> Scheduler --> MCD
  Web -->|Owner dispatch| Sim[Simulation and pair diagnostics]
  Sim --> RTE
  Sim --> SDC
```

## Physical trial states

```mermaid
stateDiagram-v2
  [*] --> Blocked
  Blocked --> Ready: local review and matching configuration
  Ready --> Blocked: expiry, cancellation or mismatch
  Ready --> Submitted: one confirmed release
  Ready --> Failed: submission failure
  Submitted --> Verified: exact peer callback
  Submitted --> Timeout: 30 seconds
  Verified --> Blocked: recheck before next trial
  Failed --> Blocked
  Timeout --> Blocked
```

Routing ACK and NACK are parallel observations. The [hybrid sequence](HYBRID_DEMONSTRATION.md) shows the signed data path.
