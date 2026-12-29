# Prompts for the coding agent

Order: Prompt 1, then Prompt 2, then Prompt 3 (AGENTS.md section 9 items 1-6 are already done). Each on its own branch, one prompt at a time.
Prompt 3 (UI) needs the API from Prompts 1 and 2. In every prompt: read AGENTS.md first, keep the layer rules, never
weaken a test, stop after two failed attempts, final reply at most 15 lines.

---

## PROMPT 1: application logic

This task explicitly allows the changes below even though AGENTS.md says "no new features". Nothing else.
One item at a time, one commit each. Verify each problem by reading the file before changing it.

**L1. "No target" is treated as a sensor fault** (`mcd/ultrasonic.py`, `app/prx.py`, `app/node.py`).
An HC-SR04 gives no echo when nothing is within about 4 m (the normal case on an open road). Today any invalid reading
for 1 s sets `fault=True` and falls back to level 0 ("Clear").
- No echo / out of range = "no target": level 0, NOT a fault.
- Sensor fault = something that cannot be a real echo (ECHO already high before the trigger, ECHO stuck high until the
  timeout) or a driver exception, lasting at least 3 s. A fault must never look like "Clear".
- Smallest possible RTE change to carry this; update its table and the function count in `docs/rte_api.md`, add tests in
  `rte/test.py`. Keep 0xFFFF as the invalid distance.
- `docs/hardware.md`: a disconnected sensor looks like "no target"; use the hardware test to check it.

**L2. Remote alerts** (`app/alr.py`).
- Beep only for a NEW alert or an ESCALATION (higher level, or kind impact) from a node, not for every packet.
- Hold a remote alert for at least 2.5 x the sender period of the radio it arrived on (LoRa period is 5 s, the hold is 5 s now).
- The same (node, kind, level) within 2 s over both radios counts as one alert.
- Keep the last 5 remote alerts, not only the last one.

**L3. Readable node names.** Map known ids to names (V2 and V3 from `node_id_from_name`, `SIM_V2_NODE_ID`,
`SIM_V3_NODE_ID`); unknown ids show as `node 0x1234abcd`.

**L4. Approach trend, display only** (`app/prx.py`). From the last 1 s of valid, median-filtered distances:
"closing", "steady" or "receding" with cm/s. It must NOT change level, buzzer or LED. Pure function with tests.

**L5. Additive `/api/state/` fields** (never remove or rename existing ones; `tests/test_web.py` depends on them):
`no_target`, `trend` {state, cm_per_s}, `remote_alerts` (up to 5: name, node, kind, level, distance_cm, radio, age_s),
`mesh.last_rx_age_s`, `zigbee.last_rx_age_s`, `server_time`. Tests for each field.

Do NOT change `app/imp.py`. I will measure on the Pi whether the buzzer's own vibration triggers the sensor first.

---

## PROMPT 2: diagnostics backend (logs, packet log, sensor data, mode switch, hardware jobs, export)

Goal: everything the new Logs, Radio, Hardware and System tabs need, with tests, before any front end work.
Layer rules stay. Web views never touch hardware: anything that reads or drives a pin or radio runs in the ONE runtime
thread (a job queue: one job at a time, real alerts have priority and abort a job, outputs forced off after every job).
Diagnostic helpers for `web` live in a new module such as `rte/diag.py` with names NOT starting with `RTE_`, like
`rte/sim_support.py`, so the 26-function L5 list stays exact.

**D1. Log buffer.** A `logging` handler that keeps the last 2000 records of all project loggers (id, time, level,
logger, message) in a bounded deque, plus a rotating file `logs/avs.log` (1 MB x 3, git-ignored). The level of the
project loggers can be changed at runtime (INFO / DEBUG). Replace ad-hoc `NodeRuntime.log` text events with real log
records, keeping the event list the dashboard already uses. Log at least: start and stop, mode changes, level
changes, impacts, faults, radio connect and disconnect, every TX and RX decision, test runs, export requests.

**D2. Packet log** (`sdc/alert_link.py` and the links). A bounded ring (last 500) of every TX and RX on Meshtastic and
Zigbee: id, time, radio, direction, source and destination, portnum, size, raw hex, decoded fields (kind, level,
distance, node, seq), and a result: `ok`, `bad_signature`, `bad_format`, `replay`, `duplicate`, `tx_fail`. Text
messages (TEXT_MESSAGE_APP) are recorded too: today they are dropped when the alert link polls. Never log the HMAC key.

**D3. Sensor history.** In the runtime thread keep the last 10 minutes of ultrasonic samples (time, cm or null, valid,
echo duration in us, measurement time in ms) and 1 s buckets of vibration edges (count, raw level). Also keep per
step: step duration, and a counter of steps that took longer than 100 ms. A cached pin snapshot (level of every pin in
`config.PIN_TABLE` that is a GPIO), refreshed by the runtime thread.

**D4. Mode switch Simulation / Hardware / Auto at runtime.**
- `mcd.config` gets one override that `simulation_mode()` checks before the environment (do not mutate `os.environ`).
- A function (in `app/node.py`) that: refuses while a real alert is active, stops the runtime, forces outputs off,
  deinitializes the RTE, applies the new mode, starts the runtime again, and returns a per-subsystem result
  `{sensors, meshtastic, zigbee}` each with `real` or `simulated` and a reason (for example "lgpio not installed",
  "no XBee found", "port ambiguous").
- In Hardware mode never fall back to simulation silently: a missing part is reported `offline` with the reason.
  If the GPIO driver cannot start, return to the previous mode and say why. The switch must be safe on a laptop.
- Not persistent: the boot mode stays `MCD_SIMULATE`. Add an optional "save as default" only if it is a git-ignored
  `data/settings.json`; skip it if it makes the change large.
- `POST /api/mode/` with `{mode, confirm: true}` (CSRF, POST only). `GET /api/mode/` returns mode, source, per-subsystem state.

**D5. Hardware test jobs** (runtime-thread jobs, each returns a result dict with raw data):
buzzer pulse and LED pulse (at most 2 s, existing rules); `ultrasonic burst` (N = 10-100 reads: list of values,
min, max, mean, standard deviation, invalid count, read time); `vibration watch` (edges per second for T seconds);
`buzzer-vibration test`: count edges for 2 s with the buzzer off, then 2 s with it on, then 2 s off, and report the three
counts (this tells me whether the buzzer shakes the sensor); radio tests (send test text, send test alert, wait for
loopback in simulation). Keep the existing component tests working and add these to the same list with PASS / FAIL.
Hardware jobs are refused in simulation where they only make sense on real hardware, with a clear message.

**D6. System information** `GET /api/system/`: versions (Python, Django, meshtastic, pyserial, lgpio present or not),
resolved gpiochip and its label, `/dev/serial/by-id` devices with their classification and the port each radio uses,
the pin table with the cached live level, runtime thread alive, steps, average and maximum step time, mode.
Environment variables shown with `DJANGO_SECRET_KEY`, `MESH_HMAC_KEY` and anything containing KEY, SECRET, TOKEN or
PASSWORD replaced by `***`.

**D7. Query and export endpoints (GET, read-only):**
`/api/logs/?level=&logger=&q=&since_id=&limit=`, `/api/packets/?radio=&direction=&result=&since_id=`,
`/api/sensors/history/?seconds=`, and downloads: `/api/export/logs.txt`, `logs.jsonl`, `packets.csv`, `sensors.csv`,
`tests.json` (last test report) and `bundle.zip` (all of them + `system.json` with the redacted configuration, the pin
table, versions and the current state). Every export includes the time, the mode and the git commit if available.
Test that no export contains the HMAC key or the Django secret key (set known values in the test and search the bytes).

**D8. Small access control.** The service listens on 0.0.0.0 with no login. If `DASHBOARD_TOKEN` is set, every POST
endpoint and every export requires it (ask once, then keep it in a cookie; compare in constant time). If it is not set,
behaviour stays as today and the README says the dashboard is open to the whole network. Add it to `.env.example`.

Tests for every item. Document the new endpoints and the mode switch in `docs/architecture.md` and `docs/testing.md`.

---

## PROMPT 3: UI redesign with tabs

Replace the look and the navigation of the web UI in `web/templates/web/*`, `web/static/web/css/app.css` and
`web/static/web/js/*`. Python logic stays; use only the API from Prompts 1 and 2.

### Visual style: dark tech, black / purple / green
- Tokens as CSS variables: background near-black with a violet tint (`#07040d`), panels `#0e0a16`, lines `#2b1d45`,
  primary accent purple `#a259ff` (glow `#7c3aed`), "OK / live" neon green `#2ee66b`, text `#ece8f5`, muted `#8b84a0`.
  Hazard colours are fixed: caution `#f5d90a`, warning `#ff8a1f`, danger and impact `#ff3b4e`.
- Look: cards with a 1 px purple border and a soft glow, small corner accents, a faint dotted-grid background made with
  CSS gradients, monospace tabular numerals for all measured values, big numbers in neon green, a thin gradient border on
  the state banner, a small "heartbeat" dot that blinks on every successful poll, inline SVG icons (one sprite, no icon font).
- Mode pill: SIMULATION = purple outline with a flask icon; HARDWARE = solid green with a chip icon. Always visible.
- Performance on a Raspberry Pi kiosk: no `backdrop-filter`, no large blurs, no animated shadows; animate only
  `transform` and `opacity`; respect `prefers-reduced-motion`. No framework, no CDN, no web fonts, no build step
  (the Pi may be offline); system font stack plus `ui-monospace`. Front end under about 120 KB in total.

### Shell and navigation
- Left icon rail (56 px, labels on wide screens, bottom bar on phones) with five tabs:
  **Dashboard, Radio, Hardware, Logs, System**. The active tab has a glowing marker.
- Top bar (about 40 px): the mode pill as a segmented control `SIM | HW` (click opens a confirmation dialog that says what
  will happen: outputs off, runtime restarts, a few seconds; then shows progress and the per-subsystem result from
  `POST /api/mode/`; on failure it shows the reason and the mode stays), LoRa and Zigbee chips (connected / offline /
  SIMULATED, "last RX n s ago"), the heartbeat dot, and an always visible **Stop all** button.
- Primary screen is an 800x480 touch display with no scrolling on the Dashboard; it must also work at 390x844 and
  1280x800. Touch targets at least 48 px. Tabs are real routes so a reload keeps the tab.

### Tab 1: Dashboard (driver view)
1. **State banner** (full width, about 90 px), the dominant element. One state, highest priority first: CONNECTION LOST,
   SENSOR FAULT, IMPACT, DANGER, WARNING, CAUTION, NO TARGET, CLEAR. Word + icon + colour; danger and impact pulse.
2. Left 60 %: very large distance ("--" for no target), proximity bar with ticks at 30 / 80 / 150 cm and a marker,
   the trend from Prompt 1 (`closing 25 cm/s`), and a 30 s sparkline drawn client-side (inline SVG, no library).
3. Right 40 %: Outputs (buzzer, LED, impact icons), Remote alerts (last 3: name, kind icon, level chip, distance,
   "n s ago" updating every second, fading after expiry), last 3 log lines with "Show all" opening the Logs tab.
4. A remote alert never replaces the local state banner; it has its own highlighted row.
5. Connection lost: if `/api/state/` fails or takes more than 2 s (AbortController), grey out the values, show the
   CONNECTION LOST state with the age of the last good update, retry every 500 ms.
6. Demo drawer (only when sensors are simulated): bottom sheet with the distance slider and presets, vibration
   injection and the V2 / V3 remote alert buttons, so one screen shows cause and effect.

### Tab 2: Radio (Meshtastic + Zigbee messages)
- Sub-tabs **Messages** and **Devices** (the current Devices page moves here, same features).
- Messages: live table from `/api/packets/`: time, radio, direction (TX / RX arrows), node name, kind, level, distance,
  seq, size, result badge (`ok` green, `bad_signature` red, `replay` and `duplicate` orange, `bad_format` grey). Text
  messages included. Click a row for a detail sheet: raw hex, decoded fields, the explanation of the result.
- Filters: radio, direction, result, node, free text. Pause / resume, clear view, auto-scroll, counters per result.
- Actions (POST, confirm for anything that transmits): send test text, send test alert (kind, level, distance).
- Buttons to download `packets.csv`.

### Tab 3: Hardware (test bench; works in both modes, the data source is labelled)
- **Pins:** table of the GPIO pins with name, direction, live level (coloured dot), from `/api/system/`.
- **Buzzer and LED:** pulse buttons (max 2 s, disabled while a real alert is active, with the reason shown).
- **Ultrasonic:** live distance chart (last 60 s) with valid and invalid markers; "Burst test" (10 / 50 / 100 reads)
  showing min, max, mean, standard deviation, invalid count, read time and a small histogram; a simple verdict
  (for example "spread within +-2 cm") that is clearly marked as a guide only.
- **Vibration:** live raw level, edges per second chart, total edges, "Tap test" (waits for an edge, PASS / FAIL) and the
  **Buzzer-vibration test** with the three counts shown as bars and a plain sentence ("buzzer on: 12 edges vs 0 with
  it off: mount the sensor away from the buzzer").
- **Radios:** send test, last result, counters.
- **Simulation inputs** (only in simulation): distance slider and presets, inject vibration edges.
- **Test report:** every test result is added to a list with time, mode and raw data; buttons "Run all" and
  "Download tests.json". Each test shows PASS / FAIL / SKIPPED with the reason.

### Tab 4: Logs (working log and debugging)
- Live log viewer from `/api/logs/`: columns time, level badge, logger, message; monospace; new lines appended.
- Filters: minimum level, logger, free-text search; pause / resume, auto-scroll, clear view, copy visible lines.
- Debug switch: a toggle for INFO / DEBUG (calls the endpoint from D1) with a visible "DEBUG ON" badge.
- Download buttons: `logs.txt`, `logs.jsonl`.
- Colour only for level badges; the text itself stays readable.

### Tab 5: System
- **Mode** card (same control as the top bar, plus the per-subsystem result and reasons).
- **System info** from `/api/system/`: versions, gpiochip and label, serial devices and the port each radio uses,
  runtime thread, steps, average and maximum step time, count of steps over 100 ms. The redacted environment table.
- **Export center:** buttons for `bundle.zip`, `logs`, `packets.csv`, `sensors.csv`, `tests.json`, each with its size and
  time range; a note that secrets are removed.
- **Access:** if the server requires `DASHBOARD_TOKEN`, a small login form; otherwise a notice that the dashboard is open.
- **Maintenance:** reset counters (with confirm).

### Constraints
- Keep CSRF handling, polling, and every element id used by existing tests, or update those tests in the same commit.
- English only. "SIMULATED" must be visible wherever a part is simulated. No dummy data in production code paths.
- Text contrast at least 4.5:1. Never rely on colour alone (icon or word with every colour).
- Every action that changes hardware or mode is POST, CSRF-protected and asks for confirmation; polling and exports are GET.
- Tests: new template elements, the state-priority function (small separate JS file or Python helper so it can be
  tested), tab routes, and that every page renders with `MCD_SIMULATE=1`.

### Acceptance
1. `MCD_SIMULATE=1 DJANGO_DEBUG=1 python manage.py test` passes.
2. If a headless browser exists: screenshots of every tab at 800x480, 390x844 and 1280x800, and of the Dashboard in the
   states clear, caution, warning, danger, impact, no target, sensor fault, connection lost, and with a remote alert.
   No horizontal overflow anywhere, no scrolling on the Dashboard at 800x480. If there is no browser, say so; do NOT
   claim the layout was checked visually.
3. Switch Simulation to Hardware on a laptop (no GPIO): the UI shows the reason and the mode stays Simulation.
4. Final reply: at most 15 lines: what changed, tests, screenshots taken or not, open issues.