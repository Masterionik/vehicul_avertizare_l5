# Phase 3D · AVS demonstration and verification

28 December 2026 · feature/avs-finalization

**Software and SIMULATED walkthrough verified. Supervised physical hybrid acceptance remains open.** No new physical trial, RF configuration change, firmware operation or GPIO actuation was performed. [Phase 3C](PHASE_3C_REPORT.md) remains the evidence for prior broadcast delivery. The earlier [verified callback screenshot](screenshots/phase3c/dual-verified.png) belongs to that run.

## Phase 3D.1 · 28 December 2026

**Physical RF acceptance BLOCKED.** At 19:34:42 EET the existing AVS listener on port 8033 (PID 55741) owned both ttyACM0 and ttyUSB0. Read-only state and Radio Lab requests confirmed a running hybrid worker, SIMULATED sensors and output commands, and both connected LoRa Meshtastic protocol identities. The worker reported AVS_TEST matched, EU_868, LONG_FAST, slot 1, +1 dBm configured on both, no offset, no frequency override and duty override off. Connection timestamps were 17:22:56 UTC for B (Wireless Paper) and 17:23:15 UTC for A (XIAO). These are live session metadata from the existing owner. No second serial client was opened.

The operator had no fresh independent frequency observations. The nominal 869525000 Hz cannot fill either observation field. No release or trial was requested. Firmware, radio profiles and physical GPIO were untouched. Bidirectional text, signed HMAC callbacks, proximity through physical RF to Driver Mode, CLEAR, expiry, Event Center correlation and receiver latency remain unverified in this run. [Phase 3C](PHASE_3C_REPORT.md) records earlier broadcast results and delays for test packets. It does not establish delivery of the current sensor sample.

### Map and interface evidence

The network response used Django's same-origin referrer policy, suppressing the cross-origin Referer required by the [OpenStreetMap tile policy](https://operations.osmfoundation.org/policies/tiles/). The bundled Leaflet version creates images without a policy option. Only tile images now request strict-origin before assigning the URL. The browser supplies its own origin, user agent and normal HTTP cache handling. The official HTTPS layer remains opt-in with linked attribution, no bulk downloads or automatic retry after failure. The original 403 response was not independently captured.

Firefox 157 rendered [Bucharest streets and attribution](screenshots/phase3d1/online-1280x800.png) with 12 decoded 256-pixel-wide tiles. A dispatched image error removed the layer and retained all four markers. A 12-second loading timeout also returns to the grid. Marker selection, Fit Vehicles and Reset View were exercised. The [Pi grid](screenshots/phase3d1/map-800x480.png) shows all four positions. Physical identities have solid borders, virtual identities dashed borders and selection a gold ring. New pair RX events draw brief links when both positions are known. [SIMULATED signed reception](screenshots/phase3d1/delivery-800x480.png) was checked separately from physical delivery.

The [driver](screenshots/phase3d1/driver-remote-800x480.png) uses validated range for the obstacle and updates numeric and warning text immediately. Reduced motion suppresses decorative transitions. The [RF form](screenshots/phase3d1/authorization-1280x800.png) starts with four empty required fields. All [25 screenshots](screenshots/phase3d1/) use isolated SIMULATED AVS data. The revision shown in diagnostics predates the commits.

### Verification

With the project environment and hardware tests off, `python -m mcd.test` ran 79 with 4 skipped, `python -m rte.test` passed 81 and `MCD_SIMULATE=1 DJANGO_DEBUG=1 python manage.py test` ran 546 with 5 skipped. Django check and syntax checks for project JavaScript passed. `node --test tests/*.js` passed 15 tests. The first Django run forced an extra radio simulation override that interfered with four mode tests. The documented environment resolved those failures. Replacing the obsolete duplicate theme with a compatibility import reduced the frontend to 114436 bytes under the existing 122880-byte limit.

`AVS_CHECK_OSM=1 python scripts/phase3d_screenshots.py` exercised online tiles, four viewport sizes and ten SIMULATED scenarios. The focused offline follow-up `python scripts/phase3d_screenshots.py --network` checked the final touchscreen scroll position, authorization fields and signed delivery animation. Engineering pages can scroll vertically.

## Original Phase 3D run and inspection

Run `./scripts/start-avs.sh simulation 8034` and open http://127.0.0.1:8034/. The default port 8033 already had a Python listener during validation. It was left running. The 8034 launcher smoke test observed a valid sample, all three simulation flags and SIMULATED output. Vehicle Network, Radio Lab, Leaflet JS and the network API responded with HTTP 200. SIGINT exited with code 0.

See the [final demo](FINAL_DEMO_SCRIPT.md), [profile commands and SSH forwarding](RUN_PROFILES.md), [HMI](HMI_DESIGN.md), [vehicle model](VEHICLE_NETWORK.md), [hybrid procedure](HYBRID_DEMONSTRATION.md) and [traceability matrix](REQUIREMENTS_TRACEABILITY.md).

## Implementation

| Area | Changes |
| --- | --- |
| Driver and Overview | Independent remote hazard and expiry, front range and sample age, impact, command source, radio health, uptime, recent range and event counts |
| Vehicle Network | New /network/ and /api/network/, sim/network.py and sim/vehicles.py. Four separate identities, display names, explicit demo positions, local Leaflet and schematic |
| Radio Lab | Existing /radio/ and /api/radio-lab/. sim/supervision.py, sim/radio_lab.py, sdc/radio_pair.py and sdc/pair_monitor.py reuse both sessions and the receiver correlation path. Broadcast default, direct option, measured trial statistics and one confirmation per send |
| Simulation Studio | /simulation/ drives existing inputs with ten scenarios. The virtual link control affects V2 or V3 only. app/alr.py now recognizes a simulated same-source CLEAR |
| Event Center | New /events/ and web/timeline.py. Filtered browser CSV and up to 240 retained observations from runtime, vehicle and pair records |
| Engineering | Shared chart, lab wiring reference, step and revision diagnostics, academic validation, Settings preferences and restart guidance |
| Lifecycle | scripts/start-avs.sh and the existing owner queue. No second hardware runtime or new RTE functions. Extra state fields use /api/state/?instruments=1 to preserve the original schema |

The Event Center samples USB and lifecycle changes when the network snapshot is requested. Brief transitions between observations can be missed. Its retained counts include both ends of a trial. Radio Lab instead correlates rows by trial ID and divides received trials by submissions still represented in the 60-row window. Pending submissions are in that denominator. Latency uses observed successful callbacks only. Receiver timestamps and host delays do not establish automotive timing guarantees.

## Software evidence

From the repository root with the project virtual environment, MCD_SIMULATE=1, MCD_HW_TESTS=0 and DJANGO_DEBUG=1. Node was available through the existing /tmp/avs-node wrapper.

| Command | Observed |
| --- | --- |
| python -m mcd.test | 79 run, 4 skipped, no failures |
| python -m rte.test | 81 passed |
| python manage.py test | 546 run, 5 skipped, no failures |
| python manage.py check | No issues |
| node --test tests/*.js | 5 files passed |
| node --check on each project script and local Leaflet | Passed |
| bash -n scripts/start-avs.sh | Passed |
| python scripts/phase3d_screenshots.py | Firefox 157, 10 scenario outcomes checked, 21 PNGs |

The screenshot harness starts an isolated SIMULATED worker and a temporary Firefox profile. It checks document width at 390×844, 800×480, 1280×800 and 1920×1080, and checks Driver Mode height. Engineering pages can scroll vertically. [All screenshots](screenshots/phase3d/) are SIMULATED. Examples include [CLEAR](screenshots/phase3d/driver-clear-800x480.png), [CAUTION](screenshots/phase3d/driver-caution-800x480.png), [DANGER](screenshots/phase3d/driver-danger-800x480.png), [remote warning](screenshots/phase3d/driver-remote-800x480.png), [no data](screenshots/phase3d/driver-no-data-800x480.png), [map](screenshots/phase3d/map-1280x800.png) and [schematic](screenshots/phase3d/network-1280x800.png). The map capture uses the offline grid. External tile loading was not exercised. Diagnostics shows the checked-out revision at capture time, before the remaining local commits.

Initial checks exposed a delayed color change, exact state schema regressions and a virtual CLEAR that retained the previous warning. The final runs checked corrected behavior. The simulated radio loss and recovery sequence observed V2 offline then available while V3 stayed available. The remote hazard scenario showed 300 cm local CLEAR and remote L3. The next clearing sequence finished at L0.

## Open physical questions

The Phase 3C logs distinguish USB enumeration from successful protocol handshakes. Review of sdc/meshtastic_link.py found independent retry workers, identity checks and exponential backoff. The software recovery tests passed. The cause of intermittent XIAO silence remains unknown. No direct-address retest or positive routing ACK was obtained. No automated fallback changes the requested address mode.

The physical launcher checks record presence and operator attestation only. Independent electrical, range, actuator and shutdown measurements remain necessary. One XBee cannot demonstrate peer delivery. For the next supervised run collect fresh timestamped sender, receiver, HMAC, CLEAR and expiry evidence using the [hybrid checklist](HYBRID_DEMONSTRATION.md).
