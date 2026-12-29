# Phase 1 dashboard contract

Use JSON POST bodies with the Django CSRF header. When DASHBOARD_TOKEN is configured, send X-Dashboard-Token on POST /api/access/token/. Success sets an HttpOnly session cookie for subsequent requests and exports. Invalid credentials return 401. Use HTTPS for network access. The System page clears the input after submission. Existing protected routes also accept the header. Mode reads use the public system snapshot for the selection indicator.

| Endpoint | Contract |
| --- | --- |
| GET /api/state/ | Existing keys retained. Check running, sensor_fault, no_target and distance_cm before interpreting level zero. Mesh and Zigbee connected describe local links. For an alert, use its radio to select the corresponding simulated flag. |
| GET /api/system/ | mode includes mode, source and subsystems. Each subsystem has the legacy state and a display status. GPIO availability describes the host. Pin levels are cached by signal_name. |
| GET and POST /api/mode/ | Send mode sim, hw or auto with confirm true. The raw environment value may also be 1 or 0 on read. Refusal returns 409. Invalid requests leave the worker intact. Initialization errors report rolled_back. |
| GET /api/devices/ | radios, vehicles, devices and log. Inspect link.owned, usb_present, connected, simulated, device, last_contact and error where available. Firmware and names come from device data. node_id at the link root is the AVS identity. Cached peers do not prove receipt. |
| POST /api/devices/scan/, add/, {id}/{action}/ | Scan lists host candidates. Add takes host and port. Actions are connect, disconnect, test and remove. Confirm disconnect and remove. A successful connect request may still be pending. Poll device state. Physical message tests use the separate pair diagnostic. |
| POST /api/mesh/test/ | Optional text, up to 200 encoded bytes. SIMULATED local send only. Real RF is blocked. |
| GET /api/packets/ and /api/logs/ | rows carry packet source, dest, raw_hex and provenance or event fields. The modem filter is modem and directions are rx and tx. Unsupported debug and reset controls were removed. |
| GET /api/sensors/history/ | seconds and limit bound rows. The vibration array contains independent one-second edge buckets. |
| POST /api/sim/distance/, vibration/, remote-alert/ | distance_cm, count, or vehicle plus script and optional radio. V2 and V3 scripts are clear, caution, warning, danger and impact. delivered describes simulated queue insertion. |
| GET /api/sim/demo/status/ and POST start/ or stop/ under the same prefix | Five simulated steps. Start may return 202. Stopping removes the generator. |
| POST /api/pulse/{output}/ and /api/outputs/off/ | duration_ms is 1–2000. Pulse requests can be refused during alerts. Outputs may be reasserted by a warning. POST /api/distance/read/ reads the latest sample. |
| GET /api/tests/ and POST /api/tests/run/ | Send name. Component results are immediate. For jobs, 202 means queued. Poll results by name. A refused or completed job may respond immediately. The all action runs the component list once. |
| GET /api/export/{kind}/ | logs.txt, logs.jsonl, packets.csv, sensors.csv, tests.json and bundle.zip use trailing slashes. tests.json includes runtime job results. |

Use outcome when present and status otherwise. Legacy component status PASS can mean a software assertion passed. SIMULATED identifies simulated success. SKIPPED and BLOCKED describe unavailable prerequisites. An absent result means NOT RUN. No dashboard component PASS alone proves physical actuation or RF receipt. A stopped runtime displays RUNTIME STOPPED, an unavailable sample displays NO DATA unless a higher priority warning applies, and loss of polling displays CONNECTION LOST.

Phase 2 adds /overview/ and keeps the existing API. /devices/ opens the registry. /simulation/ and /tests/ open standalone workspaces. The legacy /hardware/?sub=sim-inputs and /hardware/?sub=test-report links render these same pages.

## Phase 1.5 Hardware Lab additions

All routes and status codes remain unchanged. Read the following fields together from GET /api/state/ while running.

| Field | Interpretation |
| --- | --- |
| sensor_status | VALID, NO_TARGET, NO_DATA, FAULT, STALE or DISABLED. Require VALID and a non-null distance before displaying a clear range |
| sample_age_ms | Monotonic milliseconds since the last acquisition, including an invalid read. Null before acquisition or following a step error. At 500 ms the distance becomes null |
| vibration_state | Latest combined raw digital input, 0 or 1. Null without a fresh snapshot. Use vibration_edges_total for activity |
| impact_min_edges | Configured threshold for the 300 ms window. The existing impact flag reports the active hold |
| alert_pattern | OFF, MANUAL, PROXIMITY_1, PROXIMITY_2, PROXIMITY_3, IMPACT, REMOTE or DISABLED. The pattern persists through silent phases |
| output_source | SIMULATED, GPIO or DISABLED. Existing buzzer and led values are commanded levels. Physical feedback is unavailable |

GET /api/system/ includes bcm, header, default and enabled on GPIO entries in pins.rows. Count enabled LED rows for the configured inventory. Enabled describes configuration. Check mode.subsystems.sensors separately for availability. An omitted VIB2 has no live pin reading.

GET /api/sensors/history/ adds source (SIMULATED or GPIO) to newly recorded sample and vibration rows. Filter on valid before plotting raw distance_cm, which retains the 65535 sentinel. POST /api/outputs/off/ also cancels pending output jobs. See [integration scenarios](HARDWARE_INTEGRATION.md) and [state transitions](ALERT_STATE_MACHINES.md).

## Phase 2.5 simulation and link status

POST `/api/sim/reset/` uses the existing CSRF and dashboard authorization checks. Send an empty JSON object. The owner requires simulated GPIO, two simulated application links and no active job other than the demo. A conflict returns 409 and an unavailable worker returns 503. Success returns 200 with `ok`, `source` (SIMULATED) and the target `distance_cm` (300). Wait for a fresh VALID state before reading the restored distance. The reset retains diagnostics, packet history, sequence numbers and replay guards.

The mesh and zigbee objects in GET `/api/state/` also expose `owned`, `usb_present` and `transport`. Check simulated first. A local serial or protocol session cannot verify peer reception.

## Pair monitor

GET `/api/radio-lab/` returns expected `ids`, ready serial `nodes`, reported `compatibility`, the RF `block` reason and up to 60 newest-first `history` rows. The read-only dashboard can display message content. Use a private local bench and non-sensitive messages. Null metrics are unavailable.

POST the same path with CSRF and configured dashboard credentials. Example body

```json
{"source":"A","dest":"B","mode":"SIMULATED","kind":"TEXT","text":"Bench message"}
```

Choose distinct A/B endpoints and TEXT (1–200 UTF-8 bytes), CLEAR, CAUTION, WARNING, DANGER or IMPACT. Success returns 200 with a SIMULATED RX row. Invalid parameters return 400, RF mode 409, stopped runtime or failed send 503 and missing simulated reception 504. Test IDs correlate simulated rows only. Packet IDs belong to radio observations.
