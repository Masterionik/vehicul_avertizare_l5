# Demonstration release readiness · 28 December 2026

**Ready for the local SIMULATED demonstration and supervised hybrid private-channel broadcasts.** [Phase 3C](PHASE_3C_REPORT.md) verified decoded text, signed alerts and CLEAR in both directions. Direct addressing failed with NO_CHANNEL. XIAO may require a restart. Physical GPIO remains unverified. Use the [tested startup command and walkthrough](DEMO_SCRIPT.md). The [Phase 2.5 report](PHASE_2_5_REPORT.md) records verification and limitations.

## Startup review

- The development command binds loopback and uses `--noreload` for one process. It forces simulation, disables physical tests and GPIO, and selects simulated radios. Confirm the labels before presenting. For the separate hybrid demonstration use [profile 2](RUN_PROFILES.md).
- Both shell scripts passed `bash -n`. The current checkout lacks execute bits on the installer and kiosk script. Invoke a script through Bash if needed during later authorized deployment. The kiosk unit already uses `/bin/bash`. The installer enables and starts units immediately. Do not run it for this demo.
- The installer resolves the repository, invoking user and home, and expects `.venv/bin/python` and `.env`. These paths and `manage.py` exist. Both substituted service templates passed `systemd-analyze verify` on temporary copies. No unit was installed, enabled or started. The service binds all interfaces and reads its own environment. Review exposure, authentication, GPIO settings and static assets before deployment.
- The optional kiosk checks Chromium-family executables and waits for the dashboard on port 8000. Chromium, curl and xset were found. The script proceeds after its retry loop even if the server never responds. Graphical login, X authority, fullscreen behavior, startup timing and touch input still require Pi acceptance.

## Requirements and evidence

This is a working traceability map. L2 groups the system requirements and hardware assumptions. Confirm grading terminology against the course rubric.

| Lab and scope | Documentation and source | Tests and browser evidence |
| --- | --- | --- |
| L2 · inputs, warning outputs and hardware constraints | [Mapping](GPIO_PIN_MAPPING.md), [configuration](../mcd/config.py) | [Integration checks](../tests/test_phase1_5.py), [Hardware Lab](screenshots/phase2_5/hardware-lab-1280x800.png) |
| L3 · layered software and data flow | [Architecture](architecture.md), [IOC](../ioc/__init__.py), [scheduler](../sched/__init__.py) | [Layer checks](../tests/test_layers.py), [Overview](screenshots/phase2_5/engineering-overview-1280x800.png) |
| L4 · driver interfaces | [Integration](HARDWARE_INTEGRATION.md), [GPIO](../mcd/pcs.py), [ranging](../mcd/ultrasonic.py) | [MCD tests](../mcd/test.py), [configuration](screenshots/phase2_5/settings-1280x800.png) |
| L5 · runtime environment contract | [API tables](rte_api.md), [RTE](../rte/__init__.py) | [RTE unit suite](../rte/test.py), [Validation](screenshots/phase2_5/validation-1280x800.png) |
| L6 · application behavior | [State machines](ALERT_STATE_MACHINES.md), [worker](../app/node.py), [demo](../app/demo.py) | [Application](../tests/test_app.py), [reset](../tests/test_phase2_5.py), [five steps](screenshots/phase2_5/simulation-1280x800.png) |

## Radio status and remaining gates

| Indicator | Evidence required |
| --- | --- |
| SIMULATED LINK | An open software link. Simulation takes priority even if a USB path exists. |
| USB CONNECTED | Local owned serial session and present USB path. A serial opening alone cannot establish protocol or peer readiness. |
| PROTOCOL READY | Local LoRa Meshtastic handshake. TCP sessions do not imply USB ownership. |
| RF BLOCKED | No physical submission is currently authorized. Check both sessions, settings and the one-use release. |
| RF VERIFIED | Fresh matching decoded callback from the intended receiving USB session. Broadcast reception does not establish direct delivery or an ACK. |

See the [prior USB inventory](HARDWARE_INVENTORY.md) and [breadboard checklist](BREADBOARD_ACCEPTANCE_CHECKLIST.md). Wiring, ECHO protection, physical sensor accuracy and response, LED and buzzer operation, Zigbee serial and peer tests, direct messages, sustained radio stability and service boot and shutdown remain open. No academic report or presentation is included.
