# Regression · SIMULATED

All checks ran with physical GPIO disabled. Python used the project virtual environment. Node v24.22.3 was available through the existing /tmp/avs-node wrapper.

| Command | Observed result |
|---|---|
| python manage.py test tests.test_phase3a tests.test_radio_pair tests.test_ownership tests.test_layers | 26 passed |
| python -m mcd.test | 79 run, 4 skipped, 0 failures |
| python -m rte.test | 81 passed |
| python manage.py test | 518 run, 8 skipped, 0 failures on corrected invocation |
| node --test tests/test*js | 4 files passed |
| python manage.py test tests.test_phase1_contract.PhaseOneContracts.test_dashboard_states tests.test_ui.StatePriorityTests.test_resolve_state_priority tests.test_web_js | 3 passed with Node on PATH |

The first full Django invocation included MCD_RADIO_SIMULATE=1. This overrode four missing-device and ambiguous-device tests that deliberately change MCD_SIMULATE. All four failed. Removing the extra override restored the documented test environment. The corrected Django command used MCD_SIMULATE=1 MCD_HW_TESTS=0 MCD_GPIO_ENABLED=0 DJANGO_DEBUG=1. Node was outside PATH on this invocation, so its three skipped checks were run separately. No assertions were relaxed.
