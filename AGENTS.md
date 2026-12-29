# AGENTS.md: Proximity and Impact Warning System (AVS)

Read this file first. Keep changes small. If a rule here conflicts with a request, stop and ask.

## 1. Purpose and scope
University project, course "Proiectarea sistemelor incorporate" (labs L1-L5). A vehicle node on a Raspberry Pi
measures distance (ultrasonic), detects impacts (vibration), warns with a buzzer and an LED, and shares signed alerts
over Zigbee (short range) and LoRa Meshtastic (long range). **Warning only: never control brakes or engine.**

**Current graded deliverable: L5 RTE.** It consists of `rte/__init__.py`, `rte/test.py` (the lab's `unit.c`) and
`docs/rte_api.md`. Anything else is supporting code. L5 baseline is DONE and must
stay green: the 26 RTE functions, their tables and `rte/test.py` change only as section 9 says.

Core (must stay small and clean): `mcd`, `ioc`, `sched`, `rte`, `app`, `sdc` links and packets.
Optional (fix bugs or support the approved dual-node integration only): `sim`, `sdc/registry.py`, kiosk scripts.

**Amendment (owner, 2026-12-08, UI redesign task):** the whole web UI (templates, `app.css`, JS) may be redesigned.
Python behaviour of `web/api.py` may only gain NEW fields (additive); no existing key, URL or status code changes.
No new Python packages, no JS framework, no build step, no CDN, no web fonts (the Pi has no internet in the car).
Docker may add OS packages in the image only.

## 2. Hardware truth (this is ALL the hardware that exists)
- Raspberry Pi 5 (target) and Pi 4 (development, host `Pi4Master`). Raspberry Pi OS, Python 3.11+, GPIO through `lgpio`.
- HC-SR04: TRIG=GPIO23, ECHO=GPIO24 through a 1 kOhm + 2 kOhm divider (Pi pins are 3.3 V). VCC=5 V.
- Active buzzer on GPIO17 through an NPN transistor (1 kOhm base). On/off only. LED on GPIO27 (330 Ohm).
- Vibration modules (SW-420 type), digital: VIB1=GPIO22, optional VIB2=GPIO25, powered from 3.3 V. Count rising edges.
- Zigbee: ONE XBee3 on a USB adapter, 9600 baud, transparent mode. With one module there is no peer, so Zigbee
  receive can only be tested in simulation. Never claim a Zigbee link was verified over the air.
- LoRa Meshtastic, stock firmware, no custom firmware: Raspberry Pi 5 hosts independent USB sessions for Seeed XIAO ESP32-S3
  with Wio-SX1262 and Heltec Wireless Paper. Both may represent independent vehicles and simultaneously
  transmit and receive under appropriate operating conditions. Heltec V3 is optional. Full simulation
  and hybrid SIMULATED sensors with real radios are supported. Write "LoRa Meshtastic", never "LoRaWAN".
- NOT present: GPS, MPU6050 or any I2C sensor. No code, docs or UI for them.
- Serial names are unstable: identify devices through `/dev/serial/by-id/*`, overrides `ZIGBEE_PORT`, `MESHTASTIC_PORT`.
- Anything simulated must be labelled `SIMULATED` in logs, API and UI.

## 3. Language
English only: code, comments, docstrings, commits, logs, UI text, API fields, docs.

## 4. Architecture
```
web -> app -> rte -> ioc / sdc / sched -> mcd          sim -> rte, sdc
```
| Layer | Role | May import |
| --- | --- | --- |
| `mcd` | drivers: `pcs` GPIO, `ultrasonic`, `usb`, `tim`, `config` | nothing from the project, no Django |
| `ioc` | logical channels to drivers | `mcd` |
| `sched` | 100 ms / 1 s / 60 s ticks | `mcd` |
| `sdc` | packets, transports, Meshtastic and Zigbee links | `mcd`, pyserial, meshtastic |
| `rte` | the ONLY door from `app` to the BSW, plus signals between app modules | `ioc`, `sdc`, `sched` |
| `app` | pure logic: `prx`, `imp`, `alr`, `rpt`, `node` | `rte`, stdlib |
| `sim` | scripted remote vehicles, device manager | `rte`, `sdc` |
| `web` | Django dashboard and API | `rte`, `app`, `sim` |
Nothing imports upward. `tests/test_layers.py` enforces this with `ast`; never weaken it. `rte/diag.py` and
`rte/sim_support.py` are part of `rte` (they may import `ioc`, `sdc`, `sched`, `mcd.config` through the existing rules only).
Threading: ONE runtime thread (`app/node.py`, 100 ms step) touches hardware. Web views only read signals or enqueue
a request. Shared state is lock protected.

## 5. RTE contract (lab L5)
26 functions in `rte/__init__.py`, documented one table each in `docs/rte_api.md`:
Name | Description | Parameters (name, type, description, interval) | Return value | Reentrant (Yes/No).
- Naming: `RTE_vSetX(u8Value)`, `RTE_u8GetX()`, `RTE_u16GetX()`, `RTE_tGetX()`. Prefix `v` void, `u8`/`u16` unsigned,
  `b` bool, `t` dict or tuple.
- Binary values are real ints 0 or 1 (reject bool, float, None, str, 2, -1). Invalid parameters are IGNORED: no change,
  no exception. Setters and signal writers return nothing.
- Adding, renaming or removing an RTE function means updating, in the same commit: the code, its table in
  `docs/rte_api.md`, the function count in that file, and a test in `rte/test.py`.
- `DocumentationTests` in `rte/test.py` fails if docs and code disagree. Keep it.
- Simulation hooks for `web` and `sim` live in `rte/sim_support.py`, diagnostic helpers for `web` in `rte/diag.py` (Prompt 2);
  neither starts with `RTE_`. The count stays 26 except for the one small change allowed by item L1 (then 27, docs and tests updated).

## 6. Code conventions
- Keep existing MCD names (`PCS_vSetOutputGpio`, `USB_u16Write`, `TIM_bHasElapsed`, ...). Adding functions is allowed.
- Constants (thresholds, periods, pins) live in one place per module. No magic numbers in logic.
- A change in behaviour needs a test that fails before and passes after. Never weaken or delete a test to get green.
  No vacuous assertions (`assertTrue(True)`).
- Safety: buzzer and LED are forced off on shutdown, on runtime stop and after any step error.
- Security: key from `MESH_HMAC_KEY` (dev default must log a warning). No secrets, hard-coded hosts or IPs in git.
- No dummy data in production code paths. Generated files (`data/`, `logs/`, `reports/`, `staticfiles/`, `.venv/`) are
  git-ignored. Never commit or zip `.venv`.

## 7. Commands
```
MCD_SIMULATE=1 python -m mcd.test
MCD_SIMULATE=1 python -m rte.test                       # L5 unit test
MCD_SIMULATE=1 DJANGO_DEBUG=1 python manage.py test     # everything (354 tests at last check, 4 hardware tests skipped)
MCD_HW_TESTS=1 MCD_SIMULATE=0 python -m mcd.test        # on the Pi only, with the wiring connected
```

## 8. Raspberry Pi 5 bring-up (acceptance order; stop at the first failure)
1. `sudo apt install python3-lgpio python3-venv`; venv with `--system-site-packages`; user in groups `dialout`, `gpio`.
2. `gpiodetect`: note which chip is `pinctrl-rp1`. Run
   `python -c "from mcd import pcs; print(pcs._resolve_gpiochip())"` and compare. Set `MCD_GPIOCHIP` if they differ.
3. Buzzer and LED pulse test (`MCD_HW_TESTS=1`), then the vibration edge test (tap the sensor).
4. Ultrasonic: 20 reads at a known distance (for example 50 cm, 100 cm). Record the spread; valid if within +-2 cm
   after the PRX debounce. Check the ECHO divider with a multimeter before connecting.
5. Meshtastic: check both USB identities and RF conditions, then validate decoded text and signed alerts both ways.
6. Zigbee: only check that the serial port answers (`+++` then `OK`, `ATVR`). Report it as "serial verified, radio link
   not verified" unless a second XBee exists.
7. `sudo ./scripts/install-service.sh`; reboot; confirm buzzer and LED are off at boot and after `systemctl stop`.

## 9. Work status and open work
Continue development aligned with AVS objectives. Phase 3C and subsequent work may include real dual-node
Meshtastic communication, bidirectional messaging, signed alerts, serial recovery, Engineering Workbench
and Driver Mode integration, hardware validation, hybrid demonstrations, automated tests, documentation,
necessary bug fixes and architectural improvements. Preserve the L5 contract and report hardware evidence separately.

## 10. Rules for the agent
- Work on the current branch. One small commit per open-work item, message `fix(layer): ...` or `docs: ...`.
- Open only the files named in the task. Do not print whole large files or the whole repo.
- If a test fails twice, stop and report the failing output instead of looping.
- Do not claim a hardware behaviour is working unless a hardware test or a measurement on the Pi proves it; say
  "simulated" or "not verified" instead.
- Final reply of each task: at most 15 lines: what changed, test command and result, open issues. Do not paste files.