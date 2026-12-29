# AVS operator guide

Start in the [SIMULATED development environment](HARDWARE_INTEGRATION.md#safe-development). Open the local Django root in Firefox. Use browser fullscreen for a kiosk. The interface provides warnings only.

```text
Driver Mode  /  ⇄  Engineering  /overview/
                    ├─ Radio Lab     /radio/ → /devices/
                    ├─ Hardware Lab  /hardware/
                    ├─ Simulation    /simulation/
                    ├─ Diagnostics   /logs/ → /radio/#messages-card
                    ├─ Validation    /tests/
                    └─ Settings      /system/
```

## Read Driver Mode

Check the top bar for runtime, local radio links and provenance. SIMULATED includes software inputs. In mixed operation check the sensor source below the measurement. UNKNOWN means the first state request failed. During a connection outage the last known profile remains visible. A local link does not establish a remote connection.

The confirmed thresholds are 30, 80 and 150 cm. The runtime applies three-sample confirmation and release hysteresis. An earlier warning can persist while the value is unavailable. A missing value shows a dash. NO TARGET means no usable echo. NO DATA, a sensor fault, a stopped worker and a lost connection cannot establish clear range. Impact and remote indicators are independent. LED and buzzer show software commands only.

## Demonstrate the system

1. In Settings inspect the subsystem table. For a fresh scenario in full simulation, choose Reset scenario on the Simulation page. Changing profile turns outputs off and restarts the runtime. Use Access for protected commands and exports.
2. Open Simulation and start the demo before sending any remote alert. Follow 120, 80 and 30 cm, six edges and recovery at 300 cm. A non-default impact threshold may change the result. Stop ends the job early and the runtime records that interruption as FAIL.
3. For manual operation use the slider or numeric input and Apply. Presets act immediately. No target injects no echo. Recover restores 300 cm. Inject vibration edges to test the impact hold.
4. Choose V2 or V3, a script and a simulated transport. Queue alert means local insertion. Check the remote indicator and Diagnostics. The generator aborts if the runtime retains a remote alert, even after its hold expires. Choose Reset scenario before repeating the demo. This clears pending inputs and holds while keeping evidence and replay checks. See the [demonstration procedure](DEMO_SCRIPT.md).
5. In Validation inspect outcomes and download tests or the evidence bundle. SIMULATED reports a software result. PASS applies only to the named check. BLOCKED and SKIPPED indicate unmet prerequisites. NOT RUN means no result is available.

## Investigate a reading

- Overview groups current sensor, output and local link states with recent alerts, events and test counts.
- Hardware Lab reads the latest sample and displays its age, source and recent valid history. Check the effective BCM mapping. Manual LED and buzzer requests accept 1–2000 ms. Outputs off cancels test pulses. An active warning may reassert commands. Hardware-only jobs remain disabled in simulation.
- Radio Lab separates local SIMULATED text, signed loopback, the host broker and blocked RF. Select a packet row for payload details. Use Devices for discovery, saved sessions and supported connection actions. Leave physical devices disconnected during simulation. The [CLI procedure](RADIO_IMPLEMENTATION.md#modes-and-evidence) requires free ports and an independent operator session. Broker records stay on the host.
- Diagnostics filters recent events by severity, logger or message. Pause to inspect, copy or export. Packet records have their own filters. Settings also provides the system snapshot, subsystem assignments and export links.

See the [state machines](ALERT_STATE_MACHINES.md), [API contract](API_CONTRACT.md) and [screenshot index](screenshots/phase2/README.md).

## Bidirectional bench test

In Radio Lab, compare the USB identity and reported settings for each node. Choose a sender or receiver, or press Swap. Select TEXT and enter a message, or preview a signed test level. Send SIMULATED runs locally even without physical sessions. Expand Message & metrics for IDs, full timestamps, decoded fields and signal values. Overview and Diagnostics show the latest pair reception. History clears when the runtime stops.

Real RF controls remain disabled. USB CONNECTED and PROTOCOL READY describe local communication. HOST ONLY refers to the separate broker. No row implies verified RF delivery. Driver Mode keeps its own sensor and warning state.
