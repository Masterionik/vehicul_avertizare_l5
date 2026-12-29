# Alerting Vehicle System (AVS)

**Phase 3D** · After [installation](docs/INSTALLATION_GUIDE.md), run `./scripts/start-avs.sh simulation` and open http://127.0.0.1:8033/. See the [final demo](docs/FINAL_DEMO_SCRIPT.md), [results](docs/PHASE_3D_REPORT.md) and [operating profiles](docs/RUN_PROFILES.md).

AVS is a Raspberry Pi 5 warning node for the university course *Proiectarea sistemelor incorporate*. It estimates proximity from ultrasonic echoes, detects possible impacts from vibration edges and warns the driver through one LED, an active buzzer and a dashboard. The project supports two physical LoRa Meshtastic nodes, hybrid operation with SIMULATED sensors and a fully SIMULATED demonstration. **AVS only issues warnings. It never controls the engine or brakes.**

[Demonstration](docs/DEMO_SCRIPT.md) · [Installation](docs/INSTALLATION_GUIDE.md) · [Academic index](docs/INDEX.md) · [Phase 2.6 report](docs/PHASE_2_6_REPORT.md)

## Readiness for 4 January 2027

| Status | Evidence and scope |
| --- | --- |
| **SIMULATED AND VERIFIED** | Local dashboard startup, automated suites, scenario reset and [five-step presentation](docs/DEMO_SCRIPT.md) |
| **USB VERIFIED** | Prior [independent USB handshakes](docs/HARDWARE_INVENTORY.md) with Seeed XIAO S3 and Heltec Wireless Paper |
| **PHYSICAL HARDWARE NOT VERIFIED** | Breadboard, GPIO levels, range accuracy, impact response, actual warnings, XBee serial and service lifecycle |
| **PRIVATE BROADCAST VERIFIED** | [Phase 3C evidence](docs/PHASE_3C_REPORT.md) covers both directions, signed alerts and CLEAR. Direct addressing failed with NO_CHANNEL |
| **PLANNED** | Phase 3A electrical review and supervised measurements, followed by separate communications and deployment acceptance |

## Run the demonstration

Use Raspberry Pi OS 64-bit, Python 3.11+ and a checkout of `feature/avs-finalization`. For a fresh Pi follow [host setup and cloning](docs/INSTALLATION_GUIDE.md#prepare-the-host). From the repository root on a fresh checkout run

```bash
sudo apt update
sudo apt install python3-venv python3-lgpio gpiod nodejs
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements-pi.txt
```

For a computer without Pi hardware use `requirements.txt` in a Python venv. In a clean shell run this one-process command without loading credentials or attaching peripherals.

```bash
MCD_SIMULATE=1 MCD_HW_TESTS=0 MCD_GPIO_ENABLED=0 MCD_RADIO_SIMULATE=1 AVS_IMPACT_MIN_EDGES=3 NODE_AUTOSTART=1 DJANGO_DEBUG=1 .venv/bin/python manage.py runserver 127.0.0.1:8000 --noreload
```

Open [Driver Mode](http://127.0.0.1:8000/) and [Simulation](http://127.0.0.1:8000/simulation/). Check Running, SIMULATED and two SIMULATED LINK labels. Choose **Reset scenario**, wait for VALID at 300 cm and select **Start demo**. Watch 120 cm CAUTION, 80 cm WARNING, 30 cm DANGER, IMPACT and recovery. Stop with Ctrl+C.

### Driver Mode · SIMULATED

![Driver display at the danger threshold](docs/screenshots/phase2_5/driver-danger-800x480.png)

### Engineering Mode · SIMULATED

[Overview](http://127.0.0.1:8000/overview/) separates sensor health, commanded outputs and radio status. The [UI guide](docs/UI_USER_GUIDE.md) covers the lab workspaces.

![Engineering overview showing subsystem state](docs/screenshots/phase2_5/engineering-overview-1280x800.png)

## System architecture and inventory

```mermaid
flowchart LR
  US[Ultrasonic sensor] -->|protected ECHO| Pi[Raspberry Pi 5]
  Pi -->|TRIG| US
  V[Digital vibration inputs] --> Pi
  Pi --> Driver[NPN driver] --> Buzzer[Active buzzer]
  Pi --> LED[One LED with resistor]
  Pi <-->|USB| B[Wireless Paper B]
  Pi <-->|USB serial| A[XIAO S3 A]
  Pi <-->|Optional USB| X[XBee3 adapter]
  Pi <-->|HTTP| Browser[Dashboard]
```

| Item | Design or observed role |
| --- | --- |
| Pi 5, Pi 4 development target | One runtime owns hardware. Browser clients request actions |
| HC-SR04 type, SW-420 type ×1 or ×2 | Proposed TRIG/ECHO BCM23/24 and digital BCM22/25. Confirm actual models before power |
| Active buzzer and LEDs | BCM18 buzzer I/O, BCM20 red and BCM21 green with separate 220 Ω resistors |
| Two LoRa Meshtastic boards | B is the trial modem and A an independent USB session. A Heltec V3 is a design option absent from the observed pair |
| Optional Zigbee | One XBee3 design, 9600 baud, transparent USB adapter. No physical peer available |

## Software architecture

```mermaid
flowchart TD
  Web[Django dashboard and API] --> App[Node worker · PRX IMP ALR RPT]
  Web --> Sim[SIMULATED vehicles and device manager]
  Sim --> RTE
  Sim --> SDC
  App --> RTE[Runtime environment and signals]
  RTE --> IOC[Logical I/O]
  RTE --> SDC[Packets and radio links]
  RTE --> Sched[Scheduler]
  IOC --> MCD[GPIO ultrasonic USB timing]
  Sched --> MCD
  SDC --> MCD
```

The worker targets 100 ms steps. Proximity logic filters readings, impact logic counts rising edges and alert logic prioritizes warnings. The dashboard reads snapshots and queues requests. A stale or missing distance cannot establish a clear path. See [state machines](docs/ALERT_STATE_MACHINES.md).

| Repository path | Contents |
| --- | --- |
| `mcd/`, `ioc/`, `sched/` | Drivers, channels and ticks |
| `rte/`, `app/`, `sdc/` | L5 interface, application logic and communication |
| `web/`, `config/`, `manage.py` | Offline UI, Django settings and launcher |
| `sim/`, `diag/`, `tests/` | Scripted vehicles, diagnostics and regression tests |
| `scripts/`, `docs/` | Service templates, kiosk, procedures, diagrams and evidence |

## Configuration and physical startup

Generate a private .env with [these instructions](docs/INSTALLATION_GUIDE.md#configure-once). The [example](.env.example) defaults to simulation. Replace placeholders, keep the dashboard token private and use a shared AVS signing key. Shell launches require explicit environment loading. Do not copy production credentials into a demo.

**Physical startup is gated.** Identify the sensor and buzzer, confirm chip and permissions and complete the [electrical checks](docs/BREADBOARD_ACCEPTANCE_CHECKLIST.md). Never connect 5 V ECHO directly to GPIO. Use [profile C](docs/RUN_PROFILES.md) first for supervised GPIO with SIMULATED links. Use profile 3 for full physical startup only after acceptance.

For LoRa Meshtastic, [identify both by-id paths](docs/RADIO_CONFIGURATION_GUIDE.md), use [Phase 3C hybrid startup](docs/RUN_PROFILES.md) to manage both USB sessions. Use D for one session or E for two with GPIO disabled. Verify hardware band, region, preset, slot and channel compatibility privately. A local handshake cannot prove RF delivery. Scripted V2/V3 vehicles remain SIMULATED.

## Test and troubleshoot

From a clean Bash shell with Node available run

```bash
source .venv/bin/activate
unset MCD_RADIO_SIMULATE MCD_GPIO_ENABLED
export MCD_SIMULATE=1 MCD_HW_TESTS=0 DJANGO_DEBUG=1
python -m mcd.test
python -m rte.test
python manage.py test -v 2
python manage.py check
node --test tests/test*js
for f in web/static/web/js/*.js tests/*.js; do node --check "$f" || break; done
```

If the page is unreachable, check `fuser -v 8000/tcp` before starting another worker. For NO DATA inspect sensor_status and sample_age_ms in `/api/state/`. For missing devices confirm by-id paths and ownership. [Troubleshooting](docs/TROUBLESHOOTING.md) covers recovery and safe return to simulation.

### Phase 3A radio bench

[Launch Radio Lab](docs/RUN_PROFILES.md#phase-3a) for isolated SIMULATED bidirectional text and signed alert tests. Both physical USB sessions were verified with GPIO disabled. RF remains blocked. See the [acceptance report](docs/PHASE_3A_REPORT.md).
