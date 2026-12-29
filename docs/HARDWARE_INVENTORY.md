# AVS hardware inventory · 28 December 2026

The Raspberry Pi host exposed two USB serial devices. The [USB transcript](evidence/phase1/usb.txt) records both full by-id paths, session times, modem responses and host-only bridge IDs. [Runtime evidence](evidence/phase1/runtime.txt) shows both leases held concurrently and a clean stop. The sandbox hid USB, so these checks ran directly on the host.

| Evidence | Node A | Node B |
| --- | --- | --- |
| Host USB identification | 2886:0059 Seeed XIAO S3 | 10c4:ea60 CP210x bridge |
| Alias at inspection | /dev/ttyACM0 | /dev/ttyUSB0 |
| Device-reported board | SEEED_XIAO_S3 | HELTEC_WIRELESS_PAPER |
| Firmware | 2.6.11.60ec05e | 2.6.11.60ec05e |
| ID and short name | !62f9fd48 / fd48 | !43591484 / 1484 |
| Device long name | Meshtastic Xiao 868 | Meshtastic 1484 |
| Region and preset | EU_868 / LONG_FAST | EU_868 / LONG_FAST |
| Primary channel 0 | Empty name | Custom name withheld |
| Cached other node IDs, count only | 4 | 3 |
| Physical RF variant | Wio-SX1262, 862–930 MHz | Wireless Paper V1.1, band unconfirmed |
| Application session | Registry link ready | Modem ready |

The device response confirms the user's tentative Wireless Paper identification. No Heltec V3 or XBee appeared. A user-editable name or region setting cannot identify the Heltec frequency variant. Cached peers do not establish current reachability.

**RF blocked.** The configuration comparison returned INCOMPATIBLE because primary names differed. Keys were neither printed nor compared. No application transmission, peer receipt, latency, RSSI or SNR measurement took place. No flashing or configuration writes occurred. The XIAO USB device number changed between enumerations. Use the by-id identity.

Both device files were root:dialout. No owner was visible to fuser around the sessions. The proximity service unit was absent. Sessions are closed. GPIO was explicitly disabled, with the teammate's sensors and outputs unavailable. Wiring, GPIO mapping on this Pi, measurements, boot behavior and service shutdown remain unverified. Zigbee serial and peer communication remain unverified.

## Phase 3A

[Simultaneous USB inspection](evidence/phase3a/inventory.md) confirmed both node IDs and firmware. Primary names and configured PSK bytes differ. Physical bands, antennas and peer delivery remain unverified. GPIO was disabled.

## Phase 3B · Owner-reported photo findings

* A, !62f9fd48. XIAO ESP32-S3 with CE-marked Wio-SX1262 daughterboard and articulated antenna on a coaxial pigtail. [Seeed](https://wiki.seeedstudio.com/wio_sx1262_with_xiao_esp32s3_kit/) specifies 862–930 MHz. The [enclosure kit](https://wiki.seeedstudio.com/wio_sx1262_and_xiao_esp32s3_kit_with_3dprinted_enclosure_introduction_and_assembly_guide/) lists a 2 dBi antenna. Appearance alone cannot establish that this antenna is fitted.
* B, !43591484. Wireless Paper V1.1, P287-240422, ESP32-S3 and SX1262, short external antenna on a coaxial pigtail. The [Heltec datasheet, table 1.1](https://resource.heltec.cn/download/Wireless_Paper/Wireless-Paper.pdf#page=4) distinguishes HF (863–928 MHz) from LF (470–510 MHz). [Ordering options](https://heltec.org/project/wireless-paper) include 863–870 and 902–928 MHz. No manufacturer mapping of that PCB code or V1.1 component markings to an RF variant was found. The [published V0.4 schematic](https://resource.heltec.cn/download/Wireless_Paper/) cannot establish the V1.1 assembly. Existing e-ink messages do not prove reception on this band.
* Obtain the 863–870 MHz order line or package SKU, or ask support@heltec.cn to confirm EU868 support and the applicable EU declaration using the order reference and V1.1 P287-240422. Confirm the matching kit antennas are installed or use documented compatible replacements. No further photo review is needed.

Both devices reached [USB protocol readiness](screenshots/phase3b/radio-usb-current.png) together. Follow [standalone text acceptance](REAL_LORA_TESTING.md#standalone-text-acceptance) before AVS trials.
