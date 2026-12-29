# Phase 2.5 · Demonstration readiness

28 December 2026 · `feature/avs-finalization` · baseline `55249c3`

**Ready for repeated SIMULATED demonstrations.** See the [5–7 minute walkthrough](DEMO_SCRIPT.md) and [release checklist and L2–L6 mapping](RELEASE_READINESS.md).

## Change and scope

The original demo checks the last remote record even after a hold expires. The new [protected reset](API_CONTRACT.md#phase-25-simulation-and-link-status) executes between ticks on the existing worker. It refuses missing or mixed links, disabled or physical GPIO and unrelated running jobs. It drains pending virtual frames through the normal receive path, discards pending vibration stimulus, releases simulated holds and requests 300 cm. The next scheduled sample establishes validity. The remote-abort rule is unchanged.

Reset leaves the worker, radio configuration, sequence and replay state, cumulative evidence and diagnostic rings intact. The UI distinguishes software links from USB and protocol status. Peer verification remains unavailable. No public RTE function, physical gate, service or kiosk script changed.

## Verification

| Check | Result |
| --- | --- |
| Focused Django tests for scenario, layers, demo, authentication and exports | 33 discovered, 32 passed, one real-sensor skip |
| One full `python manage.py test -v 2` in simulation | 510 discovered, 505 passed, zero failures, five skips including four physical checks |
| `python manage.py check` | Zero issues |
| `node --test tests/test*js` and `node --check` on all web scripts | Four test files passed and syntax clean |
| Local startup | Running, all simulation flags true, 300 cm, stylesheet and reset control served |
| Shell and unit review | Both Bash syntax checks and temporary unit verification passed |

The suite used the existing working tree and [Node procedure](testing.md#phase-1-verification). Regression checks cover queued and held inputs, mixed sources, refusal outside the owner, active demo cancellation, preserved log and packet IDs, duplicate frame rejection and acceptance of a subsequent signed alert.

Firefox 157 exercised a stopped demo, a 5/5 run, V2 danger, V3 warning, one successful scenario reset and another 5/5 run through Validation on the same worker. Signed simulated loopback, packet detail, hardware controls, tests and ZIP integrity also passed. API loss appeared in approximately 2.1 seconds. Driver Mode fit 800×480 and all pages passed width checks across the four target sizes.

## Browser evidence

Run `.venv/bin/python -u scripts/phase2_screenshots.py` from the repository root in the isolated local development configuration. The [15 new SIMULATED captures](screenshots/phase2_5/) show the revised live radio labels. The [Phase 2 index](screenshots/phase2/README.md) gives the same routes and dimensions. The new warning and danger captures use the exact 80 and 30 cm boundaries, including 30 cm on mobile and during impact. The [offline image](screenshots/phase2/driver-offline-800x480.png) remains unchanged. The runner checks offline behavior without replacing it.

Physical GPIO, RF, touchscreen and boot acceptance remain outstanding. This phase did not start a system service or a physical session.
