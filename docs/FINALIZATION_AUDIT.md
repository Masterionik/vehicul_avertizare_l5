# AVS finalization audit

28 December 2026 · feature-blacktrecks · baseline `b9b463d` plus the existing working tree

**Hold hardware acceptance.** The full SIMULATED suite has one failure. Default port selection can put both radio drivers on the same USB bridge. Several dashboard actions cannot perform the operation shown. No hardware test passed or failed in this audit because none was run.

## Scope and evidence

The local tracking ref was 22 commits ahead. No fetch, merge or reset was performed. Results include the existing edits to PIANO, screenshots, scripts, tests, CSS and base template. The audit adds only this report. No secrets were read from `.env`. Effective service overrides are unknown.

- **Source inspection** covered tracked project layers, deployment files, tests, scripts, templates and static assets. All 74 tracked Python files parsed under 3.13.5. References below are relative to the audited working tree. README, AGENTS, PIANO and the guides in docs describe intent. Historical prompts and earlier results are not current acceptance evidence.
- **SIMULATED checks** used the existing system-site-packages virtual environment inside the sandbox. Additional checks used Django's resolver, test client and rendered pages with autostart disabled, mocked USB discovery and fresh NodeRuntime instances. No live browser session was run.
- **Host observations** were limited to permissions, serial names, visible owners and service state. No serial session, firmware operation, radio configuration change, transmission, sensor measurement or output test was performed. The physical sensors and outputs are with another team member.

## Test and dependency record

From the repository root, with the virtual environment activated, the test runs shared these settings.

```sh
. .venv/bin/activate
export MCD_SIMULATE=1 MCD_HW_TESTS=0 DJANGO_DEBUG=1
python -m mcd.test
python -m rte.test
python manage.py test -v 2
```

| Command | Discovered | Passed | Failed | Skipped | Time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Driver unit suite | 79 | 75 | 0 | 4 | 0.659 s |
| L5 RTE unit suite | 81 | 81 | 0 | 0 | 0.314 s |
| Django full suite | 467 | 459 | 1 | 7 | 9.382 s |

The full suite includes the unit suites. `MCD_SIMULATE=1 DJANGO_DEBUG=1 .venv/bin/python manage.py check` reported zero issues.

**Failure** in `tests/test_mode.py:75–85`, `ModeTests.test_hardware_mode_does_not_fall_back_silently`, line 82.

```text
AssertionError: 'lgpio' not found in "hardware could not start: cannot open gpiochip: 'can not open gpiochip'"
```

The test explicitly overrides simulation with `hw`. The library imports but the sandbox hides the chip. The switch returned failure as expected, then the assertion required the missing-library wording. Later rollback assertions were not reached. See `mcd/pcs.py:38–49,203–213` and `app/node.py:260–295`. Mock missing library, absent chip, open failure and success separately. Keep real GPIO opt-in. A simulation environment variable alone does not isolate this test on a wired Pi.

**Skipped** were the four MCD hardware checks (buzzer/LED, ultrasonic, USB, vibration), the demo refusal case requiring real sensors, and two JavaScript checks because Node.js was unavailable (`tests/test_ui.py`, `tests/test_web_js.py`). The results in `docs/testing.md`, `docs/setup_guide.md` and AGENTS predate this run.

**Python 3.13.5** loaded Django 5.2.20, pyserial 3.5, meshtastic 2.7.11, WhiteNoise 6.12.0 and lgpio 0.2.2.0. Installed versions satisfy `requirements.txt` and `requirements-pi.txt`. Local package metadata permits 3.13 for Django, Meshtastic and WhiteNoise. pyserial and lgpio lack a Python range in this installation. Signature inspection confirmed the serial and TCP constructor keywords and sendData/sendText arguments used by AVS. This establishes import and API compatibility only. `python -m pip check` reported host package gaps for apt-listchanges/debconf and type stubs for Flask, Click, seaborn and tree-sitter dependencies. No AVS dependency conflict appeared. A clean machine install and Docker build remain unverified.

## P0 · Resolve before operating the Pi

### One physical serial device can have several owners

Host checks used `id`, `ls -l /dev/ttyACM0 /dev/ttyUSB0 /dev/serial/by-id/`, `fuser -v /dev/ttyACM0 /dev/ttyUSB0` and `systemctl is-active proximity`. Both nodes were root:dialout with group read/write. The user had dialout, gpio, i2c and spi. The service was inactive and fuser showed no visible owner at that instant. This snapshot cannot exclude privileged or later openers.

| Host path | Observed by-id identifier, abbreviated | Evidence |
| --- | --- | --- |
| /dev/ttyACM0 | Espressif Systems seeed-xiao-s3 | Consistent with the reported XIAO ESP32-S3 |
| /dev/ttyUSB0 | Silicon Labs CP2102 USB to UART Bridge | Bridge identified. Wireless Paper is plausible. Board model and firmware unverified |

No XBee appeared in this inventory. `docs/hardware.md:114–151` assumes a Heltec V3 modem. `docs/meshtastic_setup_guide.md:72–86` describes Wireless Paper. PIANO T2's V3 assumption needs confirmation.

1. **Reproduced with mocks.** With overrides cleared, auto mode, the two observed name patterns and mocked path existence, `mcd/config.py:89–110,142–188` preferred the CP2102 by-id path for LoRa Meshtastic. No XBee matched, so Zigbee retained its default /dev/ttyUSB0. Both constructors selected non-simulated transports. Those paths alias the same device. `rte/__init__.py:80–97` tries both opens, the latter at 9600 baud. No open was attempted in the mock. The risk is interference or a failed second open.
2. **Registry and remote vehicles.** `sim/devices.py:58–76,100–121` compares literal strings. `sdc/registry.py:380–417` saves tty addresses separately from by-id. An alias can bypass the guard. Repeated connect builds another link and can replace the active entry without closing it. A failed connect may trigger a raw probe. `sim/vehicles.py:49–56,137–144` separately caches V2/V3 links with no shared reservation. RTE shutdown closes only its own pair. A mode change can leave cached links using the previous backend.
3. **Pending opens.** `sdc/meshtastic_link.py:73–152` waits one second for a daemon worker. Timeout leaves it running. Another connect can start another worker, and disconnect cannot cancel a late assignment. A delayed failure can leave “connecting” set. RTE ignores connect return values and has no periodic modem reconnect in the node loop. `tests/test_packets.py:417` covers the wait bound, not ownership across teardown.

Require one owner per resolved device across roles and processes. Reject conflicting or unidentified fallback ports before opening. Verify with alias, duplicate-connect, late-completion and stop/restart tests before a single-owner bench session.

### Runtime transitions and hardware access

`web/apps.py` and `web/runtime.py` suppress the runserver parent and management commands, support NODE_AUTOSTART=0 and register exit/SIGTERM cleanup. The service and Docker use --noreload. The start guard is process-local. Multiple WSGI workers or a service plus manual server can each initialize hardware.

`app/node.py:141–189` runs the 100 ms step, shuts outputs off on step errors and joins on stop. Stop clears the thread reference before a bounded join and does not check termination before deinit. A concurrent start can clear the shared stop event. `web/api.py:134–140` stops before validating confirmation, mode or active alert and starts even after refusal. Invalid requests therefore interrupt operation and can reset state. Serialize the entire transition, validate before stopping and verify termination and rollback.

The one-thread claim in `docs/architecture.md:105–115` is incomplete. Web requests can send directly through mesh_test, component radio tests, scripted vehicles and device actions (`web/api.py:151–155,176–183,235–251,340–350`). Outputs-off calls shutdown through `app/node.py:240–245`. Job startup executes the first generator step synchronously (`app/jobs.py:326–340`). Test concurrent requests and route hardware operations through the runtime owner.

### Mixed simulation can reach a real radio

`mcd/config.py:33–52` selects simulation per subsystem in auto mode. GPIO availability checks the library and chip, without detecting attached sensors. Missing radio paths can simulate, while present paths can still fail. Forced hardware can fail GPIO startup or leave radios offline. Forced simulation selects simulated links on construction.

`app/demo.py:28–45` gates on simulated sensors alone. Injected danger or impact can reach normal transmission logic in `app/alr.py:109–118,134–160` when an auto-selected radio is real. `app/node.py:72–96` logs level, impact and RX events without guaranteed SIMULATED provenance. Isolate demo traffic and test mixed modes before connecting radios for demonstrations.

### Docker build context

The tracked exclusion file is named `dockerignore` without the leading dot. Both Compose builds use the repository root and `Dockerfile:23` uses `COPY . .`. The intended exclusions for .env, .venv and runtime data may be ineffective. Correct and inspect the build context before building or sharing an image. No image was built.

## P1 · Restore diagnostics and dashboard contracts

### Hardware status and delivery evidence

- `web/api.py:46–103` exposes per-radio simulation flags and an aggregate badge. `web/static/web/js/app.js:66–72,126–150` labels simulated links. “Connected” can mean an open simulated transport, a serial handle or a non-null Meshtastic interface. The heartbeat tracks HTTP success even when the runtime is stopped. Neither proves peer reception.
- `sdc/registry.py:292–325,343–376,414` defaults new scan records to connected, accepts a probe after failed connection, can call a simulated link active and can report test success on connection alone. `tests/test_device_registry.py:73–88` uses simulated transport and a mocked probe despite its test name. Distinguish discovery, open, protocol readiness, local send and peer receipt.
- `sim/vehicles.py:85–108` marks a positive real send delivered. `sdc/meshtastic_link.py:201–213` requests no acknowledgment. Simulated injection proves queue insertion only. `web/api.py:200–251` can report PASS from software output state or simulated measurements without consistent SIMULATED labels. Nothing here proves physical output or over-the-air delivery.
- **Reproduced in simulation** by calling `jobs.start(node.NodeRuntime(), name)` for mesh_loopback and zigbee_loopback. Both raise AttributeError for missing mesh or zigbee attributes. `tests/test_jobs.py:20–21,200–202` supplies these on FakeRuntime. Even with attributes supplied, `app/jobs.py:261–300` sends mesh text but awaits a private alert, and neither job correlates a reply. Use the RTE contract and a known peer response.
- `app/jobs.py:75,103,143` stores pulse durations where `app/node.py:100,224–237` expects absolute monotonic deadlines. Bench jobs can expire immediately. The ordinary pulse API computes an absolute deadline. Test both against a nonzero clock.

### Route audit

Compared `config/urls.py`, all 23 patterns in `web/urls.py`, `web/views.py`, `web/api.py`, `web/exports.py`, rendered templates and scripts in `web/static/web/js/`. Django resolution confirmed all four missing paths below. With autostart off, GET state, system, mode and tests returned 200. Other entries describe source contracts unless a check is specified.

| Request or control | Finding |
| --- | --- |
| GET /api/state/ and /api/mode/ | State lacks mode, so app.js:140,184 cannot highlight the selected mode. GET mode supplies subsystem details. |
| POST /api/mode/ | base.html:53–55 and system.js:65–66 send simulation/hardware. app/node.py:269 accepts sim/hw/auto. Confirmed UI values lead to 409 after stop/start. |
| GET /api/system/ | Returns mode and source only inside mode. system.js:49–62 expects subsystems and uppercase states. The mode endpoint uses lowercase. web/system.py:54–69 reads missing docs/pin_table.csv. Verified zero pin rows despite mcd/config.py defining PIN_TABLE. |
| GET /api/logs/ and /api/packets/ | Query paths and filters exist. radio.js:23 seeds from/text columns where diagnostics records source/dest and raw_hex. POST /api/logs/debug/ from logs.js:48 is missing. |
| POST /api/counters/reset/ and /api/access/token/ | Both missing (system.js:70,78). app.js sends CSRF but no dashboard token header. web/auth.py accepts a header, cookie or form token. The UI cannot establish the promised session when protection is enabled. |
| GET /api/sensors/history/ | hardware.js:82–87 fetches the same samples twice and charts absent edges as zero. app/node.py:113–129 stores vibration separately. |
| POST /api/sim/distance/ and /api/sim/vibration/ | Distance key matches. hardware.js:114 sends edges while views.py:155 reads count, causing 400. |
| POST /api/sim/remote_alert/ | Missing. hardware.js:120 sends level. The registered remote-alert/ expects vehicle, script and optional radio (views.py:159–161). |
| GET /api/sim/demo/status/ and POST start/stop under the same prefix | Routes match dashboard.js. Sensor simulation and runtime state gate execution. |
| POST /api/pulse/{output}/ and /api/outputs/off/ | Paths and duration field match. Real alerts can reassert outputs. POST /api/distance/read/ exists without a direct active UI call. |
| POST /api/mesh/test/ | radio.js:88 sends typed text. views.py:144 and web/api.py:151 use fixed test text. This is separate from signed alerts. |
| GET /api/tests/ and POST /api/tests/run/ | GET returns tests/jobs, while hardware.js:64 expects results. POST can return 202. Final job results are in tests.json. Both the run-* handler and explicit run-all listener fire for Run all. This can duplicate pulses and sends. The 2 s fetch timeout is shorter than the 3 s vibration wait. |
| GET /api/devices/ and POST scan/, add/, {id}/{action}/ | Patterns exist. Rendered Radio and Devices lack eight IDs used by devices.js, including scan. Line 65 binds to a missing element before initialization. Both radio.js and devices.js define mesh-test handlers, a duplication risk when restoring the markup. |
| GET /api/export/{kind}/ | All six linked kinds exist. Links omit the trailing slash. Verified 301 for logs.txt and tests.json. CommonMiddleware handles the redirect. Token restrictions still apply. |

### Dashboard and screenshots

Reviewed all 25 PNGs in `docs/screenshots/` as a contact sheet and inspected dashboard_danger_800x480.png at native size. The 15 tab captures from `tools/screenshots.py` use full-page rendering, which can hide viewport clipping. The eight clear, danger, offline and recovered captures correspond to `scripts/ui_screenshots.py` in SIMULATED mode. Two live-named images provide no hardware evidence.

At 800×480 the danger capture spends roughly the top 150 pixels on empty space. The brand wraps into the heading area and the large distance is cropped at the bottom. The smaller DANGER 20 cm line remains legible. The phone view stacks controls vertically. Offline and recovered images show different states but do not establish timing. `app.js:121–172` skips hidden tabs, backs off after failure and requires a previous success for NO DATA. A cold offline start stays at Connecting. `state_priority.js` orders connection loss, sensor fault, impact and proximity. A stopped runtime can still paint CLEAR alongside the stopped banner because running is outside this priority function.

## P2 · Implemented scope, duplication and documentation drift

- The warning pipeline is implemented across mcd, ioc, sched, rte and app. It includes ultrasonic status and debounce, vibration edges, impact hold, alert patterns, rate-limited signed packets, remote alert history and counters. `sdc/packets.py` and `sdc/alert_link.py` share validation and replay handling. `diag/__init__.py` provides rings, logging and export helpers. The layer, application, packet, diagnostics, auth and export tests ran in the full suite. Import checks cannot enforce thread ownership.
- **L5 discrepancy.** Counted 32 public RTE definitions. DocumentationTests in `rte/test.py:630–658` explicitly expects 32 and verifies the table names. `docs/rte_api.md:46,390` says 31 and 27 respectively. AGENTS specifies 26 with a limited allowance for 27. Resolve the graded contract with the owner before changing any function, table or test. The diagnostic helpers are in rte/__init__.py and the separate diag package. There is no rte/diag.py here.
- `web/page_urls.py` and `web/views.py:50–72` preserve old links by rendering Radio or Hardware. The old devices, simulation and tests templates are bypassed. Hardware starts on Bench regardless of the passed subtab. The legacy simulation.js and tests.js belong to bypassed templates. The tested ui-state.js is distinct from the loaded state_priority.js. Preserve compatibility links while consolidating coverage around rendered pages.
- The component-test path in web/api.py and generator jobs in app/jobs.py have different semantics and reports. The separate screenshot scripts also serve different purposes. Keep fixture evidence distinct from acceptance measurements. README's Python 3.10 minimum differs from the project's 3.11+ target. The Docker image targets Bookworm while this audit used the supplied Debian 13 environment.

## Acceptance order

1. **PIANO T1 remains open.** Isolate the mode test, enable the two JavaScript checks, and rerun the full suite. Add rendered-page contract tests, production-runtime job coverage, and mocked ownership and mode-transition regressions. Preserve the existing layer and RTE checks.
2. **T2 remains open.** Resolve port selection and lifecycle issues first. Follow AGENTS section 8 in order when the equipment is returned. Confirm board identities and roles under exclusive ownership. Record GPIO chip, physical pulses, vibration and measured distance spread separately. No physical subsystem was verified here.
3. **T3 remains open.** Correlate a signed alert with an independent receiving node's record, including sender, sequence and receipt time. A local byte count or text test cannot close T3. With one XBee only serial verification is possible. Zigbee peer reception remains SIMULATED until a second unit exists. Boot and stop output checks also remain outstanding.
