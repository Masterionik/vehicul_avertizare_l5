# Academic submission index

[Phase 3D report](PHASE_3D_REPORT.md) · [Final walkthrough](FINAL_DEMO_SCRIPT.md) · [HMI](HMI_DESIGN.md) · [Vehicle Network](VEHICLE_NETWORK.md) · [Hybrid demonstration](HYBRID_DEMONSTRATION.md) · [Traceability](REQUIREMENTS_TRACEABILITY.md)

[Phase 3C results and evidence](PHASE_3C_REPORT.md) · [Startup and shutdown](RUN_PROFILES.md) · [Physical radio trials](REAL_LORA_TESTING.md)

For the 4 January 2027 presentation, start with the [project overview](../README.md), [demo script](DEMO_SCRIPT.md) and [Phase 2.6 verification report](PHASE_2_6_REPORT.md). No external PDF, DOCX or PowerPoint presentation was found in the checkout. The Markdown walkthrough is available for rehearsal.

## Course traceability

The [release matrix](RELEASE_READINESS.md#requirements-and-evidence) maps requirements to tests and browser evidence. Confirm lab terminology with the course rubric.

| Lab | Review path |
| --- | --- |
| L2 · requirements | [Inventory](HARDWARE_INVENTORY.md), [constraints and pin diagram](GPIO_PIN_MAPPING.md) |
| L3 · design | [System and software diagrams](../README.md#system-architecture-and-inventory), [layer diagram](architecture.md), [dependency tests](../tests/test_layers.py) |
| L4 · drivers | [Acquisition and interaction diagrams](HARDWARE_INTEGRATION.md), [driver suite](../mcd/test.py) |
| L5 · graded RTE | [Implementation](../rte/__init__.py), [function tables](rte_api.md), [unit tests](../rte/test.py) |
| L6 · application | [Alert state diagrams](ALERT_STATE_MACHINES.md), [web API contract](API_CONTRACT.md), [UI design](UI_DESIGN_SYSTEM.md), [operator guide](UI_USER_GUIDE.md) |

## Deployment and evidence

- [Installation](INSTALLATION_GUIDE.md), [profiles A–F](RUN_PROFILES.md), [fault isolation](TROUBLESHOOTING.md) and [remaining acceptance gates](BREADBOARD_ACCEPTANCE_CHECKLIST.md).
- [Radio architecture and sequence diagrams](RADIO_IMPLEMENTATION.md), [board configuration](RADIO_CONFIGURATION_GUIDE.md) and [prior USB evidence](evidence/phase1/usb.txt).
- [Initial audit](FINALIZATION_AUDIT.md), [Phase 1](PHASE_1_REPORT.md), [Phase 1.5](PHASE_1_5_REPORT.md), [Phase 2](PHASE_2_REPORT.md) and [Phase 2.5](PHASE_2_5_REPORT.md).
- [Test plan](testing.md), [diagnostics](diagnostics.md), [Phase 2 capture notes](screenshots/phase2/README.md) and [Phase 2.5 screenshots](screenshots/phase2_5/). Browser captures document SIMULATED behavior only.
