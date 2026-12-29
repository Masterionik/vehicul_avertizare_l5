# Plan

## Phase 1.5 · 28 December 2026

- [x] [Software readiness](docs/PHASE_1_5_REPORT.md) verified in SIMULATED mode with 497 passes and five skips.
- [ ] [Physical acceptance](docs/BREADBOARD_ACCEPTANCE_CHECKLIST.md) blocked pending the board and electrical checks. Keep RF blocked.

## Phase 1 update · 28 December 2026

This update supersedes earlier board assumptions and task status. See [the report](docs/PHASE_1_REPORT.md).

- [x] T1 SIMULATED suite passed with 480 passes and five skips. Host package gaps remain documented.
- [x] T2 radio-only trial confirmed simultaneous USB protocol readiness for the XIAO S3 and Heltec Wireless Paper. GPIO and Zigbee were disabled.
- [ ] T3 RF blocked by differing primary channel metadata and unknown physical bands. Verify compatibility before any transmission. No peer receipt claimed.
- [ ] Resume wired acceptance and service checks after the teammate returns the hardware. Phase 2 may use the SIMULATED interface.

## G1 · Test AVS with real hardware (XIAO S3 + Heltec V3 LoRa) — active
*Done when:* All tests pass, hardware detected correctly, Meshtastic link established, alert message sent and received between nodes

- [ ] **T1** Run the full test suite (simulation mode)
  - check: python manage.py test passes with MCD_SIMULATE=1
- [ ] **T2** Verify hardware detection and Meshtastic connection _(needs T1)_
  - check: Dashboard starts, detects XIAO S3 and Heltec V3 on serial ports, Meshtastic link connects
- [ ] **T3** Test end-to-end alert message through Django interface _(needs T2)_
  - check: Send alert via Django API, verify it reaches XIAO over LoRa mesh

## Log
- 2026-12-15 17:19 goal G1 added: Test AVS with real hardware (XIAO S3 + Heltec V3 LoRa)
- 2026-12-15 17:20 task T1 added: Run the full test suite (simulation mode)
- 2026-12-15 17:24 1 report written
- 2026-12-15 17:24 task T2 added: Verify hardware detection and Meshtastic connection
- 2026-12-15 17:38 2 report written
- 2026-12-15 17:38 task T3 added: Test end-to-end alert message through Django interface
