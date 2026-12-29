# Phase 1 report · 28 December 2026

**Ready for Phase 2 work against the SIMULATED interface. Hold physical acceptance.** Both USB nodes connected independently through the AVS runtime. Current channel metadata differs. The physical frequency variants remain unknown. No RF transmission was attempted.

## Scope and implementation

Started feature/avs-finalization at 3e4b98b on the existing working tree. The scoped owner override allowed branch creation, stabilization and radio-only inspection before GPIO bring-up. No merge, push, deployment, dependency installation or image build occurred. Pre-existing edits remain unstaged. Test evidence includes those edits, especially the pre-existing paired badge changes in base.html and test_web.py. The public RTE names, lab tests and tables are unchanged.

| Commit | Files and result |
| --- | --- |
| 0a13596 | tests/test_mode.py and .dockerignore. Controlled GPIO outcomes and Docker context exclusions. |
| 3bd6f5e | mcd, ioc, rte, sdc, sim, app/node.py, web/api.py and views, tests/test_ownership.py. Canonical leases, lifecycle serialization, command dispatch, isolation and rollback. |
| 379128f | sdc/radio_pair.py, links, registry, RTE startup, API and pair tests. Independent handshakes, host bridge and gated text or signed-alert RF tests. |
| ead881e | Drivers, IOC, links, registry, scripted vehicles and ownership tests. GPIO opt-in, cancellation, serial retries and concurrent transitions. |
| 3137825 | app/jobs.py, demo, node, rte/sim_support.py and application tests. Absolute deadlines and isolated signed simulated replies. |
| f0401b2 | Web API, authentication, views, exports, system, routes, scripts, templates and contract tests. Working controls, explicit job outcomes and offline states. |
| 59ff06b | Runtime and dashboard API. Disabled GPIO produces no sample or synthetic fault. Component results remain available for polling and export. |

## Verification

| SIMULATED suite | Discovered | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: |
| MCD | 79 | 75 | 0 | 4 |
| RTE | 81 | 81 | 0 | 0 |
| Full Django suite including both above | 485 | 480 | 0 | 5 |

The initial repaired baseline was 462 passed and five skipped. The final run includes 18 additional tests. Four physical checks and one real-sensor demo case were skipped. Django check and the available JavaScript tests passed. pip check exited 1 on nine existing host dependency gaps in apt-listchanges and type-stub packages. No AVS conflict appeared in that output. No clean OS or container build was tested.

[Tests and screenshots](evidence/phase1/README.md) include the Firefox SIMULATED session. [Hardware inventory](HARDWARE_INVENTORY.md) distinguishes USB IDs, board identities, firmware and physical unknowns. [Radio implementation](RADIO_IMPLEMENTATION.md) includes six Mermaid diagrams. No local renderer was found. [API contract](API_CONTRACT.md) documents controls, modes and result semantics.

## Remaining acceptance

1. T1 passed in the supplied working tree. Keep local changes paired when integrating.
2. T2 radio-only USB and protocol checks passed for the XIAO S3 and Wireless Paper with GPIO and Zigbee disabled. The earlier V3 assumption was incorrect. The host-only bridge exchanged identity records in memory. Both serial sessions were closed.
3. T3 remains blocked. Confirm physical modules, permitted operation and matching channel configuration before a paced RF test. Neither direction has independent RF reception evidence. The verified pair path is a separate operator diagnostic. Physical RF from the dashboard remains inhibited.
4. No XBee appeared. GPIO sensors, buzzer and LED were unavailable. Complete the ordered Pi bring-up after wiring is returned. The proximity service unit was absent. Boot, stop, physical response times and longer-term reconnect behavior remain open.
