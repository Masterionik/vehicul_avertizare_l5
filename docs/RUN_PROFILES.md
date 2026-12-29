# Execution profiles

## Phase 3D launcher

Use the private trusted .env and dependencies from [installation](INSTALLATION_GUIDE.md). Run one command at a time from the repository root. Use Ctrl+C and confirm shutdown before changing profiles.

| Command | Sensors and outputs | Radios | Prerequisite |
| --- | --- | --- | --- |
| `./scripts/start-avs.sh simulation` | SIMULATED | SIMULATED | No hardware |
| `./scripts/start-avs.sh hybrid` | SIMULATED | Physical | [Bench conditions](REAL_LORA_TESTING.md), both by-id devices free, private credentials |
| `./scripts/start-avs.sh physical /path/to/record` | Physical | Physical | Completed assembly acceptance and interactive operator confirmation |

Physical is currently blocked. The launcher checks for a nonempty file and requires the operator to attest the current assembly in the terminal. Software cannot verify the record's contents. Never substitute an empty checklist or another assembly's record.

If 8033 is occupied, use `./scripts/start-avs.sh simulation 8034` and forward that port instead. Leave any existing listener alone. Only simulation accepts an alternate port.

The development server binds to 127.0.0.1 port 8033 without autoreload. In VS Code Remote SSH open Ports, forward 8033 privately and visit http://127.0.0.1:8033/ on the workstation. Keep the port local. Authenticate under Settings → Access.

```mermaid
flowchart LR
  Start --> Simulation --> Virtual[SIMULATED inputs, outputs and links]
  Start --> Bench[Authorized bench]
  Bench --> Hybrid[SIMULATED GPIO and physical radios]
  Bench --> Acceptance[Electrical and Pi sign-off] --> Physical
```

## Manual Phase 3C commands

Run one foreground worker from the repository root in Bash. Choose one of these three Phase 3C profiles. Use a private, trusted .env as described in [installation](INSTALLATION_GUIDE.md). Run the preparation and selected command in the same shell.

```bash
set -a
source ./.env
set +a
export DJANGO_DEBUG=1 NODE_AUTOSTART=1 AVS_IMPACT_MIN_EDGES=3 MCD_HW_TESTS=0
unset AVS_XIAO_PORT MESHTASTIC_PORT MCD_MESHTASTIC_PORT ZIGBEE_PORT MCD_ZIGBEE_PORT
A=/dev/serial/by-id/usb-Espressif_Systems_seeed-xiao-s3_B8F862F9FD48-if00
B=/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0
```

## 1 · Full SIMULATED demonstration

```bash
MCD_SIMULATE=1 MCD_GPIO_ENABLED=0 MCD_RADIO_SIMULATE=1 .venv/bin/python manage.py runserver 127.0.0.1:8033 --noreload
```

Use [Reset scenario and Start demo](DEMO_SCRIPT.md). Both radios and all sensor readings and outputs are SIMULATED.

## Preparation for profiles 2 and 3

Use the approved boards with their antennas attached under the [RF conditions](REAL_LORA_TESTING.md). Powered firmware may send autonomously. Check the by-id paths and stop any other owner before launch. The test Pi has a private token file for this bench. On another host set DASHBOARD_TOKEN privately as described in the installation guide.

```bash
ls -l "$A" "$B"
fuser -v "$A" "$B"
if [ -z "${DASHBOARD_TOKEN:-}" ]; then
    export DASHBOARD_TOKEN="$(cat "$HOME/.local/state/avs/phase3c/session-token")"
fi
: "${DASHBOARD_TOKEN:?configure dashboard access}" "${MESH_HMAC_KEY:?configure signing}"
export MESHTASTIC_PORT="$B" AVS_XIAO_PORT="$A" MCD_SIMULATE=0 MCD_RADIO_SIMULATE=0
```

## 2 · Hybrid physical radio

```bash
MCD_GPIO_ENABLED=sim .venv/bin/python manage.py runserver 127.0.0.1:8033 --noreload
```

Open http://127.0.0.1:8033/radio/ and check both protocol sessions. The runtime manages A and B automatically. Do not connect them again through Devices. Driver Mode shows SIMULATED local sensors and outputs. No physical GPIO is used. Use [Radio Lab](REAL_LORA_TESTING.md) to submit an approved message. Simulated sensor changes do not trigger real sends.

## 3 · Full physical AVS

Only after [electrical and Pi sign-off](BREADBOARD_ACCEPTANCE_CHECKLIST.md) with the actual GPIO assembly and actuators validated. This profile was **not run**. Use only a verified XBee assignment if connected.

```bash
MCD_GPIO_ENABLED=1 .venv/bin/python manage.py runserver 127.0.0.1:8033 --noreload
```

This enables physical sensors and outputs. Physical LoRa Meshtastic sends remain explicit supervised trials. Automatic road broadcasts are disabled.

## Stop and restart

Press Ctrl+C once in the foreground server terminal. Wait for exit and run `fuser -v "$A" "$B"`. No AVS owner should remain. Check physical outputs off when applicable. Restart with the same profile. Stopping Django does not disable autonomous radio firmware. For USB recovery see [troubleshooting](TROUBLESHOOTING.md).

## Earlier diagnostic profiles

These single-subsystem procedures predate Phase 3C. Use a fresh shell with AVS_XIAO_PORT unset. Their RF restrictions describe those procedures only.

## Common preparation for B–F

Use a fresh session per profile after [installation](INSTALLATION_GUIDE.md) and authorization for the connected equipment. Stop any existing owner. Use only reviewed .env values and collected static assets. Disconnect unrelated serial adapters because blank ports allow discovery. A powered board may send autonomous firmware traffic. Keep boards unpowered until antenna, band and operating permission are established or use an approved isolated bench.

```bash
source .venv/bin/activate
set -a
source ./.env
set +a
export MCD_HW_TESTS=0 NODE_AUTOSTART=1 AVS_IMPACT_MIN_EDGES=3
export MCD_VIB2=0
unset ZIGBEE_PORT MCD_ZIGBEE_PORT MESHTASTIC_PORT MCD_MESHTASTIC_PORT MCD_SERIAL_BY_ID_DIR
run_avs_local() {
    python manage.py runserver 127.0.0.1:8000 --noreload
}
```

Enable `export MCD_VIB2=1` only for a verified second input in C or F. For USB profiles first define A and B using the [identity checks](RADIO_CONFIGURATION_GUIDE.md#identify-the-boards). For every profile inspect `/api/state/`, `/api/system/` and `/api/devices/`. Verify output_source and each link's simulated, owned, connected and usb_present fields separately. No B–F profile authorizes a transmission. Avoid the demo, reset, physical message tests and runtime mode switches.

## B · USB with SIMULATED GPIO

Connect B, optionally A as a second independent board. No GPIO required.

```bash
MCD_SIMULATE=0 MCD_GPIO_ENABLED=sim MCD_RADIO_SIMULATE=0 MESHTASTIC_PORT="${B:?identify B}" run_avs_local
```

Expect SIMULATED outputs and samples with a physical modem. Inspect USB CONNECTED and PROTOCOL READY. For A follow the registry step in E. Zigbee stays unavailable with no adapter. Test only local status and handshake. A synthetic reading cannot validate a physical warning.

## C · Physical GPIO with SIMULATED links

After [electrical and Pi sign-off](BREADBOARD_ACCEPTANCE_CHECKLIST.md), connect the checked sensor and output assembly. Leave radios disconnected.

```bash
MCD_SIMULATE=0 MCD_GPIO_ENABLED=1 MCD_RADIO_SIMULATE=1 run_avs_local
```

Expect real sensor mode, GPIO output source and two SIMULATED LINK labels. Live inputs can activate outputs immediately. Perform supervised [individual checks](HARDWARE_INTEGRATION.md#component-checks). Do not use the pair tool or treat simulated packets as reception.

## D · One physical LoRa Meshtastic node

Only one board, no GPIO. Select B or substitute A's by-id path in the assignment.

```bash
MCD_SIMULATE=0 MCD_GPIO_ENABLED=0 MCD_RADIO_SIMULATE=0 MESHTASTIC_PORT="${B:?identify B}" run_avs_local
```

Expect DISABLED sensors and outputs, no distance and one local protocol session. Inspect model and identity in Radio Lab. No pulses, registry connection to the same port or peer test.

## E · Two physical LoRa Meshtastic nodes

Connect A and B. Use B as modem and leave GPIO disabled.

```bash
test -c "${A:?identify A}" && test -c "${B:?identify B}" && ! test "$A" -ef "$B" &&
MCD_SIMULATE=0 MCD_GPIO_ENABLED=0 MCD_RADIO_SIMULATE=0 MESHTASTIC_PORT="$B" run_avs_local
```

Open `/devices/`, Scan USB, verify A's identity and Connect A. Expect D's disabled state and two distinct ready sessions. Check the registry entry separately. No physical send. Close both sessions before a separately approved [pair inspection](RADIO_CONFIGURATION_GUIDE.md).

## F · Fully physical integration · PLANNED

Blocked until the complete [checklist](BREADBOARD_ACCEPTANCE_CHECKLIST.md) passes. Connect accepted GPIO, B, A and the identified XBee adapter for both transports. Without XBee omit its assignment and expect Zigbee offline. Set X to the confirmed adapter path.

```bash
MCD_SIMULATE=0 MCD_GPIO_ENABLED=1 MCD_RADIO_SIMULATE=0 MESHTASTIC_PORT="${B:?identify B}" ZIGBEE_PORT="${X:?identify XBee}" run_avs_local
```

Attach A as in E. Require fresh VALID samples, GPIO, USB protocol readiness and independent serial evidence for XBee. Repeat supervised output and stop checks. Physical application sends remain blocked by design. End-to-end physical alert delivery is unavailable through this startup command.

## Stop and recovery for every profile

Disconnect registry sessions first where applicable. Press Ctrl+C, wait for exit and verify outputs physically off. If unsafe, isolate power immediately. A browser close does not stop the worker. Check `systemctl is-active proximity` and `fuser -v 8000/tcp`. Resolve any remaining owner before restarting. With power isolated disconnect hardware, open a fresh shell and run A. Confirm both virtual links and SIMULATED outputs. For persistent service configuration review .env separately before any restart. See [fault isolation](TROUBLESHOOTING.md).

## Phase 3A

Run one command at a time from the repository root in a fresh shell. Stop the previous server with Ctrl+C. Use the existing private environment for dashboard authentication and signing. Bind only to loopback. Keep physical GPIO off.

Fully simulated

```bash
MCD_SIMULATE=1 MCD_RADIO_SIMULATE=1 MCD_GPIO_ENABLED=0 MCD_HW_TESTS=0 DJANGO_DEBUG=1 NODE_AUTOSTART=1 .venv/bin/python manage.py runserver 127.0.0.1:8000 --noreload
```

Two USB nodes, read-only inspection on an authorized bench, subject to the [power-up precautions](RADIO_CONFIGURATION_GUIDE.md)

```bash
A=/dev/serial/by-id/usb-Espressif_Systems_seeed-xiao-s3_B8F862F9FD48-if00
B=/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0
test -c "$A" && test -c "$B" && ! test "$A" -ef "$B" &&
MCD_SIMULATE=0 MCD_RADIO_SIMULATE=0 MCD_GPIO_ENABLED=0 MCD_HW_TESTS=0 MESHTASTIC_PORT="$B" DJANGO_DEBUG=1 NODE_AUTOSTART=1 .venv/bin/python manage.py runserver 127.0.0.1:8000 --noreload
```

Use Devices → Scan USB → Connect on XIAO only. Check both identities at /radio/. For manual RF readiness inspection use this same two-node command. There is no transmit-enabled web launch mode. Leave CLI transmissions suspended pending the [Romanian and hardware checks](RADIO_CONFIGURATION_GUIDE.md#phase-3a--romania).
