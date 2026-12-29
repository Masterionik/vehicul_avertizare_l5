# Phase 2 screenshot index

All 16 PNGs are **SIMULATED**. Firefox 157.0 captured native viewports on 28 December 2026 using the local Django application and a SIMULATED worker. No physical input, RF exchange or measured link quality is represented. The offline exercise returns HTTP 503 for API calls in the local test server. Recovery resumes normal requests.

For the historical captures use revision `55249c3`. The current runner writes [Phase 2.5 evidence](../../PHASE_2_5_REPORT.md) separately. From the project root, with the development dependencies and Firefox available, run the following command. The script sets simulation flags, disables hardware tests and uses temporary loopback ports. Use the default development configuration without dashboard token protection for this isolated run. The script writes only Phase 2 captures and checks the actual PNG dimensions. Firefox's desktop minimum width requires a 390×844 child viewport for mobile. The browser captures the frame directly.

```sh
.venv/bin/python -u scripts/phase2_screenshots.py
```

| Capture | Route | Viewport | State and provenance |
| --- | --- | --- | --- |
| [Clear](driver-clear-800x480.png) | / | 800×480 | SIMULATED 300 cm |
| [Caution](driver-caution-800x480.png) | / | 800×480 | SIMULATED 120 cm |
| [Warning](driver-warning-800x480.png) | / | 800×480 | SIMULATED 60 cm |
| [Danger](driver-danger-800x480.png) | / | 800×480 | SIMULATED 20 cm |
| [Impact](driver-impact-800x480.png) | / | 800×480 | SIMULATED six edges during danger |
| [No data](driver-no-data-800x480.png) | / | 800×480 | SIMULATED no echo, NO TARGET |
| [Offline](driver-offline-800x480.png) | / | 800×480 | SIMULATED session, API unavailable |
| [Recovered](driver-recovered-800x480.png) | / | 800×480 | SIMULATED automatic recovery at 300 cm |
| [Mobile](driver-mobile-390x844.png) | / | 390×844 | SIMULATED danger |
| [Overview](engineering-overview-1280x800.png) | /overview/ | 1280×800 | SIMULATED session summary |
| [Radio Lab](radio-lab-1280x800.png) | /radio/ | 1280×800 | SIMULATED text and signed reply |
| [Hardware Lab](hardware-lab-1280x800.png) | /hardware/ | 1280×800 | SIMULATED read, pulse request and checks |
| [Simulation](simulation-1280x800.png) | /simulation/ | 1280×800 | SIMULATED recovery and demo results |
| [Diagnostics](diagnostics-1280x800.png) | /logs/ | 1280×800 | SIMULATED event history |
| [Validation](validation-1280x800.png) | /tests/ | 1280×800 | SIMULATED worker, component and job results |
| [Settings](settings-1280x800.png) | /system/ | 1280×800 | SIMULATED profile and configured pins |
