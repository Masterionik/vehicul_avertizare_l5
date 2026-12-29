# Read-only USB inspection · 2026-12-28

The Pi user had dialout access to both root:dialout devices (0660). No owner was visible to unprivileged fuser. No active AVS system unit appeared. The existing development server used simulation. The AVS link driver acquired separate leases simultaneously and released them after inspection.

| Field | A | B |
|---|---|---|
| USB VID/PID | 2886:0059 | 10c4:ea60 |
| Alias at inspection | ttyACM0 | ttyUSB0 |
| Model | SEEED_XIAO_S3 | HELTEC_WIRELESS_PAPER |
| Node | !62f9fd48 | !43591484 |
| Firmware | 2.6.11.60ec05e | 2.6.11.60ec05e |
| Region / enabled preset | EU_868 / LONG_FAST | EU_868 / LONG_FAST |
| Slot | 0 (automatic) | 0 (automatic) |
| Frequency override / offset | 0 / 0 | 0 / 0 |
| Duty override | false | false |
| TX enabled / power setting | true / 27 | true / 27 |
| Ignore MQTT | true | false |
| Only enabled channel | 0 PRIMARY, empty name | 0 PRIMARY, Yirade_Ch01 |
| Serial lease / protocol | ready | ready |

Persistent paths are in the [launch instructions](../../RUN_PROFILES.md#phase-3a). Direct in-memory comparison of primary PSK bytes returned unequal. No keys or key derivatives were recorded. No radio writes or test transmissions were requested. The XIAO display name includes 868 but is operator-editable. Physical variants, antennas, actual frequency and ERP remain unverified. Firmware-originated emissions were not measured.
