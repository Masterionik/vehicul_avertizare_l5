# Hardware

> **Historical deployment guidance.** For Phase 2.6 follow the [installation guide](INSTALLATION_GUIDE.md), [execution profiles](RUN_PROFILES.md) and [breadboard gates](BREADBOARD_ACCEPTANCE_CHECKLIST.md). Earlier wiring, radio and startup examples do not authorize hardware activation. Physical RF remains blocked.

This is all the hardware the project uses. There is no GPS and no accelerometer.

## Bill of materials

| Qty | Part | Notes |
| --- | --- | --- |
| 1 | Raspberry Pi 4 (development) or Pi 5 (target) | Raspberry Pi OS, user in `dialout` and `gpio` groups |
| 1 | Ultrasonic sensor HC-SR04 (or compatible, 5 V) | TRIG, ECHO, VCC, GND |
| 1 | Resistors 1 kOhm and 2 kOhm | ECHO voltage divider |
| 1 | Active buzzer module, 3.3 V | on/off only (no PWM) |
| 2 | LEDs, each with a separate 220 Ohm resistor | green status and red alert |
| 1-2 | Vibration sensor module, digital output (for example SW-420) | impact detection; the second one is optional |
| 1 | XBee3 Zigbee module + USB adapter | 9600 baud, transparent mode |
| 1 | Heltec WiFi LoRa 32 V3 | the Pi's own LoRa Meshtastic modem, USB |
| 1 | Heltec e-ink Meshtastic board | simulated remote vehicle V2 |
| 1 | Seeed XIAO (nRF52840) Meshtastic board | simulated remote vehicle V3 |
| 1 | Powered USB hub, breadboard, jumper wires | the hub keeps USB radios stable |

## Pin table

| Pin | Signal type | Signal name | Definition |
| --- | --- | --- | --- |
| GPIO18 (pin 12) | DOP | BUZZER | Active buzzer module I/O (active high) |
| GPIO20 (pin 38) | DOP | LED | Red LED with a 220 Ohm resistor to GND |
| GPIO21 (pin 40) | DOP | GREEN_LED | Green LED with a 220 Ohm resistor to GND |
| GPIO23 (pin 16) | DOP | US_TRIG | ultrasonic TRIG, 10 us trigger pulse |
| GPIO24 (pin 18) | DIP | US_ECHO | ultrasonic ECHO through the voltage divider; high time = distance |
| GPIO22 (pin 15) | DIP | VIB1 | vibration sensor 1, impact pulses counted as edges |
| GPIO25 (pin 22) | DIP | VIB2 | optional vibration sensor 2 |
| 5V (pin 2) | PWR | 5V | ultrasonic VCC |
| 3V3 (pin 1) | PWR | 3V3 | buzzer VCC and vibration modules (3.3 V logic) |
| GND (pins 6, 14, 39) | PWR | GND | ultrasonic on 6, buzzer on 14, both LEDs on 39 |
| USB (powered hub) | COM | ZIGBEE | XBee3 adapter, 9600 baud |
| USB (powered hub) | COM | MESHTASTIC | Heltec V3, 115200 baud |

The same table is defined in code as `PIN_TABLE` in `mcd/config.py`.

## Wiring

```mermaid
flowchart LR
    subgraph PI["Raspberry Pi"]
        G18["GPIO18"]
        G20["GPIO20"]
        G21["GPIO21"]
        G23["GPIO23"]
        G24["GPIO24"]
        G22["GPIO22"]
        G25["GPIO25"]
        V5["5V"]
        V33["3V3"]
        GND["GND"]
        USB["USB hub"]
    end
    G18 --> BZ["Buzzer I/O"]
    V33 --> BZ --> GND
    G20 -->|220R| LED["Red LED"] --> GND
    G21 -->|220R| GREEN["Green LED"] --> GND
    G23 --> TRIG["HC-SR04 TRIG"]
    ECHO["HC-SR04 ECHO"] -->|1k| G24
    G24 -->|2k| GND
    V5 --> VCC["HC-SR04 VCC"]
    V33 --> VIB["SW-420 VCC"]
    VIBO["SW-420 DO"] --> G22
    VIBO2["SW-420 #2 DO (optional)"] --> G25
    USB --> XB["XBee3 adapter"]
    USB --> HV3["Heltec V3"]
```

```text
ECHO voltage divider (HC-SR04 ECHO outputs 5 V, the Pi pin tolerates only 3.3 V):

   ECHO ----[ 1 kOhm ]----+----> GPIO24
                          |
                      [ 2 kOhm ]
                          |
                         GND            GPIO24 sees 5 V x 2/3 = about 3.3 V
```

### ECHO voltage divider

Never connect ECHO directly to GPIO24: 5 V can damage the Pi. Use 1 kOhm in series from ECHO to the pin, and 2 kOhm
from the pin to GND. TRIG may be driven directly from 3.3 V; the sensor accepts it. The sensor VCC is 5 V.

Timing note: the driver measures the echo pulse in software, so the result jitters by about +-1-2 cm. Valid range is
2-400 cm; anything else is reported as invalid.

A sensor that answers nothing (no echo within the timeout, or a target beyond about 4 m) is reported as **no target**,
not as a fault: on an open road that is the normal state and the alert stays at level 0. A disconnected or broken
sensor usually looks the same — no target. To check the hardware, put a wall or your hand at about 50 cm and see the
distance appear; a fault is only reported when the echo line cannot give a real measurement (already high before the
trigger, or stuck high until the timeout) or the driver raises an error, and only after 3 s of such readings.

### Output wiring

Connect each LED long leg through its own 220 Ohm resistor to its GPIO. Both short legs go to pin 39.
The application assumes an active-high buzzer module. Connect VCC to pin 1, I/O to pin 12 and GND to pin 14.

### Vibration sensors

Use modules with a digital output (SW-420 type). Connect VCC to 3.3 V (so the output stays at 3.3 V logic), GND to GND,
DO to GPIO22 (and the optional second module to GPIO25). Put a **10 kΩ pull-down resistor** between DO and GND: without it
the line floats between pulses and the edge counter reports impacts that never happened. The software counts edges, not
levels, because an impact produces short bursts of pulses. Set the sensitivity with the module's potentiometer: a good
setting stays quiet when the vehicle is parked and pulses on a knock. With only one sensor fitted, set `MCD_VIB2=0`.

Check the **polarity** of your module before trusting the count: on a normal SW-420 the comparator drives DO HIGH during an
impact (the onboard LED lights up), so the counter must watch RISING edges. Some clones use an open-collector output that
goes LOW on impact, which is the opposite; if the count fires when the LED is off, invert the edge in `PCS_vConfigInput`
for those pins or fit the module with the polarity as printed on its board.

## LoRa Meshtastic boards (Heltec V3, Heltec e-ink, Seeed XIAO)

All three run the **stock** Meshtastic firmware. No custom firmware is needed.

1. Open https://flasher.meshtastic.org in Chrome or Edge, connect the board by USB, select the device and the latest
   stable firmware, and flash it (the page is free and runs in the browser).
2. In the Meshtastic app or web client set the **region to `EU_868`**.
3. Use the **same channel** (same name and key) on every node: the project profile expects the preset `LONG_FAST` and the channel
   name `VEH`.
4. Roles in this project:
   - Heltec V3: the Pi's own modem, connected to the Pi by USB.
   - Heltec e-ink = remote vehicle V2, Seeed XIAO = remote vehicle V3. Connect them to the Pi by USB or enable WiFi on the board
     and use TCP port 4403, then set `SIM_V2_PORT` / `SIM_V2_HOST` and `SIM_V3_PORT` / `SIM_V3_HOST` in `.env`.
5. Use a quality antenna, and never power the board without one attached.

## XBee (Zigbee) setup

Configure the modules with Digi XCTU (a free tool from Digi) before using them:

- Firmware: XBee3 Zigbee 3.0.
- The **same PAN ID (`ID`)** on every module.
- One module is the coordinator (`CE` = Enabled); the others are routers or end devices that join its network.
- `AP` = 0 (transparent mode) and `BD` = 3 (9600 baud) on the module attached to the Pi.

Without an XBee the Zigbee link runs in simulation and the dashboard shows `SIMULATED`.

## Finding the serial ports

Names like `/dev/ttyUSB0` depend on the plug order: the XBee adapter and the Heltec V3 can both appear as
`ttyUSB0`. The software therefore identifies the devices by their vendor and product strings:

```bash
ls -l /dev/serial/by-id/
```

Typical entries: `usb-Silicon_Labs_CP2102...` is the Heltec V3 (CP210x bridge) and `usb-WCH-CH340...` is a board with a
CH340 bridge — these two are the adapters the boards actually use; `usb-FTDI_...` or `usb-Digi_...` is the XBee adapter.
The e-ink board appears as `usb-Espressif...` and the XIAO as `usb-Seeed...`. Do not expect an FTDI name for a Heltec: a
CP210x or CH340 cable is normal, and the classification follows the string, not the pin header. The Devices page of the
dashboard shows what was detected and how each device was classified.

If two candidates match (for example two FTDI adapters) the program does not guess: it reports the port as
"ambiguous" and you set `ZIGBEE_PORT` and/or `MESHTASTIC_PORT` in `.env` to the full `/dev/serial/by-id/...` path.
Add the user to the `dialout` group to access serial ports: `sudo usermod -aG dialout $USER`.
