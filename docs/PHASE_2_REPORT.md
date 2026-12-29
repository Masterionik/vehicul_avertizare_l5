# Phase 2 · Driver HMI and Engineering workbench

28 December 2026 · `feature/avs-finalization` · starting revision `66d3496`

**Ready for SIMULATED demonstration and documentation. Physical acceptance remains blocked.** The [operator guide](UI_USER_GUIDE.md) contains the navigation diagram and workflows. See the [design system](UI_DESIGN_SYSTEM.md) and [16 indexed browser captures](screenshots/phase2/README.md).

## Scope

The root page now presents Driver Mode. Engineering has a new Overview and reuses the existing page and API routes, including legacy Hardware subtab URLs. Only page routing and rendering changed in Python under web. The public RTE, state machines, runtime thread, authentication, serializers and physical gates remain unchanged.

The browser uses the confirmed level. It withholds invalid range numbers and suppresses clear status on missing, stale or invalid samples. A poll watchdog clears the instrument after two seconds without a successful state update. Connection recovery is automatic. The Engineering pages separate local status from peer delivery, show current job outcomes, limit event and packet histories, and read the effective pin map.

## Software evidence

Use the [development environment](HARDWARE_INTEGRATION.md#safe-development) with the [existing Node wrapper procedure](testing.md#phase-1-verification). Tests used the supplied working tree, including pre-existing local changes.

| Command | SIMULATED result |
| --- | --- |
| `python manage.py test -v 2` | 505 discovered, 500 passed, five skipped |
| `python manage.py check` | Zero issues |
| `python -m mcd.test` | 75 passed, four physical tests skipped |
| `python -m rte.test` | 81 passed |
| `node --test tests/test*js` and `node --check` per web script | All three test files and syntax checks passed |

The full suite includes MCD and RTE. The additional skip concerns real sensor demo refusal. No historical totals appear as live evidence.

Firefox Marionette exercised a loopback Django server. Driver Mode fit 800×480 without scrolling through the four distance levels, impact, no echo, recovery, failed API at startup, connection loss, runtime stop and restart. Connection loss appeared within three seconds. The browser also checked desktop and mobile layouts, the seven Engineering sections and the device registry. Engineering permits vertical scrolling. Wide tables have local scroll areas.

The browser exercised SIMULATED distance, LED pulse, outputs off, component checks, local text, signed loopback, demo start and stop, a complete five-step run, remote queue insertion, validation polling, log pause and resume, and mode cancellation. Device discovery, physical connections and profile activation were outside the browser trial. A retained remote record aborts the existing demo. The UI explains when a fresh SIMULATED session is required.

## Limits

No physical GPIO, RF, service, electrical or touchscreen acceptance occurred. The [Phase 1 inventory](HARDWARE_INVENTORY.md) remains the evidence for prior local USB sessions. Physical variants are unresolved and primary channel metadata differs. Dashboard RF transmission stays blocked. Broker records remain on the host. Zigbee peer reception remains unverified. Resume only through the [ordered physical checklist](BREADBOARD_ACCEPTANCE_CHECKLIST.md). Use these images for software illustrations and keep physical results separate.
