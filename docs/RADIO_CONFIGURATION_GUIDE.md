# LoRa Meshtastic board configuration and replacement

**USB VERIFIED** refers to [previous local handshakes](HARDWARE_INVENTORY.md). **RF BLOCKED** applies to both directions. No flashing, radio writes or transmissions are part of Phase 2.6. A powered node may operate independently of AVS. Before powering it, check the board, matching antenna, permitted operating conditions and bench authorization. If uncertain, keep it unpowered.

## Identify the boards

Stop AVS and other serial applications. Compare listings before and after attaching each approved board individually. Use a USB data cable. With both attached, run in Bash

```bash
ls -l /dev/serial/by-id/
python -m serial.tools.list_ports -v
read -r -p 'XIAO A full by-id path: ' A
read -r -p 'Wireless Paper B full by-id path: ' B
readlink -e "$A"
readlink -e "$B"
test -c "$A" && test -c "$B" && ! test "$A" -ef "$B" && echo 'Distinct device files'
systemctl is-active proximity
fuser -v "$A" "$B"
```

For one device set only the relevant variable and check that path alone. Require distinct resolved character devices for two boards. Expect an inactive or absent service and no owning PID before opening. If busy, close the identified owner normally and recheck. Do not remove lease files. A CP210x bridge is only a candidate. If identifiers collide or are missing, stop until identity is unambiguous.

## Assign, replace or expand

1. Use [profile D](RUN_PROFILES.md) for each board alone with its by-id path as MESHTASTIC_PORT. Require a live handshake, expected model, firmware and unique device ID. Previously A reported SEEED_XIAO_S3 and B HELTEC_WIRELESS_PAPER. Neither a generic USB name nor a saved device row confirms this.
2. Use B as modem in profile E. Open Devices → Scan USB. In `/api/devices/` match the serial row's by_id and resolved address to A. Choose Connect on A only. Poll until the independent link is connected and its device identity matches. Never open the row marked used by the Pi. The Add form is for TCP.
3. For an extra node repeat the single-board check, then Scan USB and Connect the new, unused row. The registry persists records in ignored `data/devices.json` and may store a tty address. Recheck by-id after every replug. A saved row can be stale. V2 and V3 scripts remain SIMULATED.
4. To replace a board, disconnect its registry session, stop the worker and confirm release. Power down before swapping. Repeat identification and all compatibility checks. Update only the local MESHTASTIC_PORT for a modem replacement, or remove the obsolete disconnected registry entry and rescan for an extra board. Restart and confirm identity and ownership again.

A Heltec V3 or another compatible board must expose the Meshtastic serial protocol supported by the installed Python library. A bare LoRa transceiver, arbitrary serial modem or USB bridge alone cannot provide this interface. Do not wire a bare module to the header. XBee3 uses a separate regulated USB adapter and ZIGBEE_PORT. See [its serial check](HARDWARE_INTEGRATION.md#communication-connections).

## Compatibility worksheet

Inspect both boards privately with an authorized read-only client, one owner at a time. Record only non-sensitive results. Close the client before AVS or diagnostics.

| Compare A against B | Required evidence |
| --- | --- |
| RF hardware | Confirm a supported EU868 assembly and matching antenna from the order, label or manufacturer. Names and firmware region cannot prove the variant |
| Region and preset | Confirm locally permitted region on both, preset mode enabled and identical preset. Previous reports showed EU_868 and LONG_FAST only |
| Frequency | Compare configured frequency slot, effective frequency and any overrides. If automatic, confirm the actual selection agrees. Unknown means blocked |
| Channels | Compare enabled indices, roles and exact names, especially primary index 0. Previous primary names differed |
| Channel key | Have the custodian verify both against the same controlled provisioning record or compare locally in a trusted client. Record only match, mismatch or unknown. Never export keys, sharing URLs, QR codes or screenshots |
| Application | Provision the separate MESH_HMAC_KEY securely for signed AVS messages. Distinguish application IDs from board IDs |

## AVS diagnostic for a later approved session

With the venv active, both paths verified and free, use the inspection step only on a cleared bench. It opens real serial sessions. No direction is supplied.

```bash
MCD_SIMULATE=auto MCD_GPIO_ENABLED=0 python -m sdc.radio_pair "${A:?}" "${B:?}"
```

Inspect device metadata privately. The USB bridge is host-only. UNKNOWN or INCOMPATIBLE requires investigation. Without region attestation even otherwise matching metadata can produce UNKNOWN. Preserve only redacted results.

**Future RF procedure, currently blocked.** Only after every comparison passes, the operator confirms local permission, antenna, airtime budget and explicit authorization for one probe, and a private signing key is loaded, use the verified region from that review. The following requests one signed clear alert from A to B.

```bash
read -r -p 'Independently verified region: ' region
MCD_SIMULATE=auto MCD_GPIO_ENABLED=0 MESH_HMAC_KEY="${MESH_HMAC_KEY:?provision privately}" python -m sdc.radio_pair "${A:?}" "${B:?}" --verified-region "${region:?}" --direction AB
```

Do not guess a region to satisfy the check. Stop on BLOCKED, failure or timeout. No automatic retry. Require peer_rx true from B's independent callback with matching packet, source, destination, port and payload within the observation window. A local packet ID, cached peers, USB CONNECTED or PROTOCOL READY alone cannot establish reception. See [implementation and evidence rules](RADIO_IMPLEMENTATION.md).

## Phase 3A · Romania

For the approved private profile, Romanian operating limits and independent two-way text test, follow [standalone text acceptance](REAL_LORA_TESTING.md#standalone-text-acceptance). The signed diagnostic above is separate.
