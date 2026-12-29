# Phase 3C · Physical LoRa Meshtastic integration

28 December 2026 · Raspberry Pi 5 · feature/avs-finalization

**Both physical boards received decoded text, signed AVS alerts and CLEAR over the private AVS_TEST broadcast channel.** Direct addressing failed with NO_CHANNEL in both directions. No positive routing acknowledgement was observed. XIAO startup remains intermittent. Use [hybrid profile 2](RUN_PROFILES.md) and the [broadcast procedure](REAL_LORA_TESTING.md) for a supervised demonstration.

## Physical bench

| Endpoint | ID | Firmware read over USB | Role and rebroadcast |
| --- | --- | --- | --- |
| A · Seeed XIAO ESP32-S3 with Wio-SX1262 | !62f9fd48 | 2.7.26.54e0d8d | CLIENT · ALL |
| B · Heltec Wireless Paper | !43591484 | 2.6.11.60ec05e | ROUTER · CORE_PORTNUMS_ONLY |

The owner updated A between sessions. AVS used independent exclusive serial interfaces selected by the [persistent paths](RUN_PROFILES.md). Earlier in Phase 3C the nodes had different channels and TX disabled. Individual writes aligned both channels, disabled the channel MQTT bridges on B, selected slot 1 on A and enabled TX after operator confirmation. Earlier backup files were preserved.

Post-update readbacks confirmed EU_868, LONG_FAST, slot 1, no frequency offset or override, TX enabled at +1 dBm, duty override off, ignore MQTT on, MQTT and both channel directions disabled. Both active primary channels matched AVS_TEST and the private key file. The operator confirmed antennas, operating permission and 869.525 MHz. The Pi did not measure radiated power or frequency. No additional settings changes, firmware writes, factory resets or physical GPIO activation were needed.

Both post-update configuration profiles and channel records were saved outside Git under ~/.local/state/avs/phase3c/after-update-vfxg8xh2. Binary profiles were parsed back and checked equal to the exports, in a mode 0700 directory with mode 0600 files. No device restore was attempted. TX remains enabled in firmware after AVS exits.

## Receiver evidence

All times UTC. [Sanitized Django events](screenshots/phase3c/radio-events.csv) include submissions, timeouts, negative routing responses and independent receptions. Times are host callback timestamps. Delays include device scheduling and serial processing. Each successful row matched the opposite USB interface, exact packet ID, source, broadcast address, port and payload within 30 seconds. MQTT paths were excluded. The callbacks omitted RSSI and SNR. The earlier operator-reported encrypted packet at −54 dBm and +6 dB was a separate observation.

| Received | Route | Packet ID | Decoded event | Delay, ms | Runtime observation |
| --- | --- | --- | --- | ---: | --- |
| 16:23:59.607 | A → B | 171797335 | TEXT · AVS AB ad275943 | 1978.8 | No alert |
| 16:24:00.486 | B → A | 3607237098 | TEXT · AVS BA 5b1214cb | 702.9 | No alert |
| 16:28:23.488 | B → A | 1875751404 | CAUTION · HMAC valid | 287.4 | L1, later expired |
| 16:30:48.733 | A → B | 3877240110 | WARNING · HMAC valid | 12442.7 | L2 |
| 16:31:08.469 | A → B | 1622246703 | CLEAR · HMAC valid | 11999.5 | L0 after previous hold expired |
| 16:31:18.823 | B → A | 182687311 | DANGER · HMAC valid | 301.6 | L3 |
| 16:31:19.300 | B → A | 2927242832 | CLEAR · HMAC valid | 133.0 | L0 during active hold |
| 16:32:05.486 | B → A | 958198353 | TEXT · AVS BA dff6ac53 | 438.6 | After USB recovery |
| 16:35:40.950 | A → B | 83176060 | Unique standalone TEXT | 21318.7 | Django stopped |
| 16:35:44.469 | B → A | 3656011066 | Unique standalone TEXT | 423.4 | Django stopped |

**Direct messaging failed.** A → B packet 2517973848 and B → A packet 3759753707 each returned a routing NACK NO_CHANNEL and timed out without a decoded receiver match. An earlier pre-update A → B trial 3984595718 also failed. The cause was not established. The successful broadcasts requested no ACK and can reach any member of the private channel. Explicit receiver selection identifies the monitored board. No automatic retry or change of address mode followed a failed submission.

**Signed alert compatibility.** Two A → B PRIVATE_APP attempts, 1163834201 and 2376794970, timed out. Heltec's reported core-only mode prompted a compatible text transport. AVS now sends the original signed 14-byte frame with an AVS1: prefix and hex encoding when the managed receiver reports CORE_PORTNUMS_ONLY. B → A uses PRIVATE_APP. Both paths verify the actual received bytes, HMAC and sender before handing a fresh matching alert to RTE. An authenticated test alert uses a synthetic 300 cm distance. No local sensor measurements were transmitted. The L5 frame has a sequence number and no signed clock field. Arbitrary incoming text cannot activate a warning.

## Runtime and stability

The B modem manages a second independent A session in the hybrid profile. Radio Lab uses the existing runtime owner, one-use local release and bounded history. No host bridge participates. Physical alert handling is scoped to the current approved trial. Unsolicited alerts and autonomous physical sensor broadcasts remain disabled. The dashboard displayed local SIMULATED readings separately from verified remote LoRa severity. CAUTION had expired by age 17.9 seconds, with a configured 12.5-second hold. No physical actuators were used.

USB enumeration alone was unreliable. A initially returned zero bytes despite an active serial path. A USB-only reset did not resolve that initial silence. A fresh enumeration at 16:23:23 enabled the post-update backup and hybrid launch. After Django restart B connected at 16:30:09.136 and A succeeded on retry at 16:30:28.343. The runtime later experienced a controlled USB-only interruption of A at 16:31:53, reported connecting at 16:31:55 and recovered at 16:31:59.477 with reconnect count 1. B kept its connection timestamp across all 13 samples. A then received new text.

Two later read-only diagnostic opens and the first standalone launch timed out on A with MeshInterfaceError. The kernel reported a further disconnect at 16:34:53 and new enumeration at 16:34:54. The subsequent standalone run passed both ways and released both ports. Long-term stability and predictable startup remain unverified. See [troubleshooting](TROUBLESHOOTING.md). The observed delays rule out treating this demonstration as a real-time safety guarantee.

## Acceptance

| Test | Result | Scope |
| --- | --- | --- |
| T01 XIAO serial | PASS | ID and firmware verified, intermittent startup |
| T02 Heltec serial | PASS | ID and firmware verified |
| T03 Both simultaneously | PASS | Standalone and Django |
| T04 Physical packet reception | PASS | Fresh opposite-interface callbacks |
| T05 Decoded A → B | PASS | Broadcast. Direct FAIL |
| T06 Decoded B → A | PASS | Broadcast. Direct FAIL |
| T07 Signed A → B | PASS | WARNING over text envelope |
| T08 Signed B → A | PASS | CAUTION and DANGER over PRIVATE_APP |
| T09 Physical CLEAR | PASS | Both directions, active cancellation demonstrated B → A |
| T10 Engineering history | PASS | Physical and SIMULATED rows in separate trials |
| T11 Driver Mode | PASS | Remote L1, L2, L3, expiry and CLEAR with SIMULATED sensors |
| T12 XIAO recovery | PASS | Controlled USB reset and subsequent reception |
| T13 Heltec during A loss | PASS | Continuous original session across recovery |
| T14 Duplicate rejection | PASS | Mocked duplicate callback and software replay tests |
| T15 Invalid signature | PASS | Mocked modified HMAC rejected |
| T16 Simulation isolation | PASS | SIMULATED history, zero physical submissions in isolation trial |
| T17 Clean shutdown | PASS | Django exited successfully, serial owners released |
| T18 Restart | PASS | Both sessions reacquired, A required retry |
| T19 Regression | PASS | See below |
| T20 Hybrid demonstration | PASS | Real broadcast alerts, SIMULATED sensors and outputs |

## Regression and screenshots

With the existing virtual environment, MCD_SIMULATE=1, MCD_HW_TESTS=0 and DJANGO_DEBUG=1, all suites below completed without failures. Node was provided by the local Electron Node runtime.

| Command | Result |
| --- | --- |
| python -m mcd.test | 79 run, 4 skipped |
| python -m rte.test | 81 passed |
| python manage.py test | 532 run, 5 skipped, including simulation and radio suites |
| python manage.py test tests.test_phase3c tests.test_phase3a tests.test_radio_pair tests.test_ownership tests.test_layers | 40 passed |
| node --test tests/*.js | 4 files passed |
| node --check on each dashboard script | Passed |

Firefox captures include [both devices](screenshots/phase3c/dual-radio.png), [decoded texts](screenshots/phase3c/history-text.png), [signed alert history](screenshots/phase3c/history-alerts.png), [node counters](screenshots/phase3c/dual-verified.png), [Driver L1](screenshots/phase3c/driver-caution.png), [Driver L2](screenshots/phase3c/driver-wrapped.png), [after CLEAR](screenshots/phase3c/driver-cleared.png), [reconnected XIAO](screenshots/phase3c/reconnected.png) and [validation](screenshots/phase3c/validation.png). Earlier [offline XIAO](screenshots/phase3c/usb-recovery.png) and [SIMULATED history](screenshots/phase3c/history-SIMULATED.png) document isolation. Captures precede the final display refinements for rebroadcast mode and alert details.
