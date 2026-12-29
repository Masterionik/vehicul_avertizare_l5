# Phase 3B · Recovery and acceptance · 28 December 2026

**Software verified in simulation. Two physical USB sessions verified. RF blocked.** [Startup, RF proposal, T1–T4 and rollback](REAL_LORA_TESTING.md). No radio configuration was applied, no physical send was requested, and no service, firmware or physical GPIO was activated by this work.

## Regression findings

The previous traces retained only false results. Holding the process lease for /run/avs-runtime reproduced both exact failures with “AVS resource busy” and successful rollback. Acquisition precedes pin validation, GPIO and serial connection. The historical owner cannot be identified from those traces. No evidence implicated serial aliases or invalid pin assignments. The mocked transitions now take genuine independent test leases. A contention test verifies refusal and rollback. Production exclusivity is unchanged.

With the lease free, the radio-only case passed alone. The mode case exposed an independent failure. ALR shutdown can lazily initialize simulated PCS before RTE starts. RTE shutdown then has no initialized runtime to release. IOC now discards that stale simulated state before explicit physical GPIO initialization. Missing library, chip and open failures still roll back.

MCD_SIMULATE=1 simulates a local sensor even with physical GPIO off. The prior CLEAR came from a valid simulated 300 cm sample. Driver Mode now identifies the local source and suppresses cached range if disabled. Remote severity stays separate.

## Evidence

* Firefox showed [local NO DATA with remote simulated L3](screenshots/phase3b/driver-disabled-remote-SIMULATED.png), [valid simulated distance with remote L3](screenshots/phase3b/driver-local-remote-SIMULATED.png) and [disabled GPIO with a real modem](screenshots/phase3b/driver-usb-disabled.png).
* After a USB disconnect during inspection, both nodes returned. Identity-checked original profiles, scoped rollback and offline proposals were parsed privately. [Dual USB](screenshots/phase3b/radio-usb-current.png) showed both protocol sessions, automatic slots and incompatible channels. [Simulated messaging with USB connected](screenshots/phase3b/radio-usb-SIMULATED.png) remained isolated.
* [Firefox pair history](screenshots/phase3b/radio-bidirectional-SIMULATED.png) shows custom text and signed CLEAR in each direction using Swap. Initial simulation used the development key. The [running server](screenshots/phase3b/radio-running-SIMULATED.png) repeated all four successfully in Firefox with the private project signing key. No simulated row claims physical ID, RSSI or SNR. [RF controls](screenshots/phase3b/radio-blocked.png) remained disabled. Callback matching, rejection and timeout were exercised with fixtures only.
* Earlier Phase 3B screenshots were retained. No hardware evidence establishes peer RF delivery, actual ERP or antenna specifications.

## Checks

From the repository root with the virtual environment active and Node on PATH, set MCD_SIMULATE=1, MCD_GPIO_ENABLED=0, MCD_HW_TESTS=0 and DJANGO_DEBUG=1.

| Command | Result |
|---|---|
| python manage.py test tests.test_mode.ModeTests.test_hardware_mode_does_not_fall_back_silently | Passed alone |
| python manage.py test tests.test_ownership.OwnershipTests.test_radio_only_never_opens_gpio | Passed alone |
| python manage.py test tests.test_phase3a tests.test_radio_pair tests.test_mode tests.test_ownership tests.test_layers | 41 passed, including after the final automatic-slot approval check |
| python manage.py test | One full run, 522 tests, 5 skipped, no failures, before the final slot check |
| python -m mcd.test | 79 tests, 4 skipped, no failures |
| python -m rte.test | 81 passed |
| node --test tests/*.js | 4 files passed. All dashboard scripts also passed node --check |
