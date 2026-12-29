# Test plan

> **Historical deployment guidance.** For Phase 2.6 follow the [installation guide](INSTALLATION_GUIDE.md), [execution profiles](RUN_PROFILES.md) and [breadboard gates](BREADBOARD_ACCEPTANCE_CHECKLIST.md). Earlier wiring, radio and startup examples do not authorize hardware activation. Physical RF remains blocked.

## 1. Automated tests (no hardware)

Run all three from the project folder with the virtual environment active.

| Command | What it covers |
| --- | --- |
| `MCD_SIMULATE=1 python -m mcd.test` | Drivers: GPIO, ultrasonic (valid range, timeout, thread safety), edge counter and debounce, USB, timers |
| `MCD_SIMULATE=1 python -m rte.test` | RTE unit test (lab L5): every RTE function, invalid arguments ignored, loopback of both radios, signals under 8 threads, lifecycle |
| `MCD_SIMULATE=1 python manage.py test` | Everything above plus `ioc`, `sched`, `tests/test_packets.py`, `tests/test_app.py`, `tests/test_layers.py`, `tests/test_web.py`, and the Prompt 2 diagnostics tests below |

Diagnostics tests (Prompt 2):

| File | What it proves |
| --- | --- |
| `diag/test.py` | log ring keeps the last 2000 records, rotation of `logs/avs.log`, runtime level change, redaction of a secret value |
| `tests/test_layers.py` | `diag` imports no other layer; `web` may not import `mcd` or `sdc` (the chip facts must go through `rte`) |
| `tests/test_jobs.py` | one job at a time, an active alert aborts a job, outputs off after every job, pulse cap refused, burst read time |
| `tests/test_system.py` | the D6 snapshot: versions, GPIO chip, serial by-id, pins, step stats, env redacted (`[redacted]`, never a value) |
| `tests/test_exports.py` | query filters (level/logger/q/since_id/result/within), export header with time/mode/commit, and that no export — text or inside the zip — contains a known secret |
| `tests/test_auth.py` | open when `DASHBOARD_TOKEN` is empty; POST and export return 401 without it; wrong token refused; cookie flow; read-only queries stay open; the token value is never returned |

### Phase 1 verification

With the existing system-site-packages venv active, run the following from the root.

```sh
export MCD_SIMULATE=1 MCD_HW_TESTS=0 DJANGO_DEBUG=1
python -m mcd.test
python -m rte.test
python manage.py test -v 2
python manage.py check
python -m pip check
node tests/test_phase1_state.js
```

The Pi had no standalone Node executable. A temporary node wrapper on PATH invoked the existing VS Code runtime with ELECTRON_RUN_AS_NODE=1 and forwarded all arguments. Node v24.22.3 ran both existing checks plus the new dashboard assertions. Each web/static/web/js file also passed node --check. [Results](evidence/phase1/tests.txt) include dependency issues.

### Regression coverage

- Layer rules: `tests/test_layers.py` fails when an import breaks the dependency rules.
- Packet: round trip, tampered byte, wrong key, replay, wrap-around, framing resync (`tests/test_packets.py`).
- Application: thresholds at exactly 150 / 80 / 30 cm, debounce, impact window and lockout, TX rate limits, shutdown forces
  buzzer and LED off (`tests/test_app.py`).
- API documentation: the documented RTE table names match the public definitions.
- Language: templates and static files must not contain Romanian words or diacritics.

## 2. Hardware smoke test on the Raspberry Pi

Wire the hardware, then:

```bash
MCD_SIMULATE=0 MCD_HW_TESTS=1 python -m mcd.test
```

After wiring is verified, start the dashboard (`MCD_SIMULATE=0 MCD_GPIO_ENABLED=1`) and open the **Tests** page. Run each component test and confirm the
physical effect:

| Test | Expected |
| --- | --- |
| Buzzer pulse | audible beep, off after at most 2 s |
| LED pulse | LED lights, off after at most 2 s |
| Ultrasonic read | a distance in cm that follows a hand moved in front of the sensor; invalid when nothing is in range |
| Vibration count | knocking on the sensor increases the count |
| Meshtastic | Local readiness only. RF requires the pair diagnostic. |
| Zigbee | One XBee permits only serial testing. Use SIMULATED loopback for reception. |
| RTE self-test | PASS |

## 3. Separate communication checks

1. Check both by-id paths and visible owners with the service stopped. Follow [radio operation](RADIO_IMPLEMENTATION.md). Keep GPIO disabled for radio-only checks.
2. Verify independent USB handshakes. The host-only bridge reports opposite-session inbox entries and no RF delivery.
3. RF is currently blocked. Only a verified configuration and independent receiver callback may establish peer receipt.
4. Zigbee peer testing is SIMULATED until two XBees are available.
5. Exercise invalid signatures and replay only through the automated packet tests.

## 4. Acceptance checklist

Fill in the table during the final demonstration.

| # | Criterion | How to check | Result (PASS / FAIL) | Notes |
| --- | --- | --- | --- | --- |
| 1 | Alert within 500 ms of the threshold crossing | Move an object from 160 cm to 70 cm; record the time to the buzzer; the 3-sample debounce takes about 300 ms | | |
| 2 | No false alarm at rest | Leave the node for 10 minutes with nothing in front and no knocks; level stays 0, no impact | | |
| 3 | Impact detected | Knock the vibration sensor 3 times quickly; impact flag, 2 s buzzer, LED flashing | | |
| 4 | Replayed packet rejected | Re-send an old packet; it is dropped and counted | | |
| 5 | Tampered packet rejected | Change one byte or use another key; it is dropped and counted | | |
| 6 | Buzzer and LED off after shutdown | Trigger a level 3 alert, then `sudo systemctl stop proximity`; both outputs are off | | |
| 7 | Remote alert from LoRa Meshtastic | Section 3 step 3 | | |
| 8 | Remote alert from Zigbee | Section 3 step 4 | | |
| 9 | Dashboard honest about simulation | Check DISABLED for an unidentified XBee and SIMULATED in simulation | | |
| 10 | Autostart after reboot | `sudo reboot`; the dashboard comes back without a login | | |

## 5. Results log

| Date | Tester | Commit | mcd tests | rte tests | manage.py test | Hardware smoke test |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-28 | Codex | 59ff06b plus existing edits | 75 passed, 4 skipped | 81 passed | 480 passed, 5 skipped | USB handshakes only |
