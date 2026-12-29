# GPIO pin mapping · proposed and UNVERIFIED

The assembled circuit has not been inspected in this phase. This table describes the design in `mcd/config.py`. Check the actual module labels, polarity, pin order, supply limits and 40-pin header orientation with the teammate before connecting anything. All directions are relative to the Pi. Keep power disconnected during wiring.

| Signal | BCM | Header | Direction | Expected interface and reset state |
| --- | ---: | ---: | --- | --- |
| BUZZER | 18 | 12 | Out | Active-high module I/O, low at startup |
| LED | 20 | 38 | Out | Red LED, 220 Ω in series |
| GREEN_LED | 21 | 40 | Out | Green LED, 220 Ω in series |
| US_TRIG | 23 | 16 | Out | Low at initialization. 3.3 V pulse. Verify the module accepts this logic level |
| US_ECHO | 24 | 18 | In | Expect idle low. Level shift any 5 V return before the Pi |
| VIB1 | 22 | 15 | In | 3.3 V digital output, rising edges, pull-down requested |
| VIB2 | 25 | 22 | In | Same, optional. Set `MCD_VIB2=0` if absent. Default includes both |
| 5V | — | 2 | Supply | Ultrasonic VCC |
| 3V3 | — | 1 | Supply | Buzzer VCC and vibration modules |
| GND | — | 6, 14, 39 | Return | Ultrasonic, buzzer and LEDs respectively |

The [Raspberry Pi GPIO specification](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio) limits logic to 3.3 V. A 5 V ECHO must never reach a GPIO directly. The legacy 1 kΩ upper and 2 kΩ lower divider gives about 3.33 V at exactly 5 V and has no margin for tolerance. Verify worst-case voltage and measure the high level with the Pi input disconnected. Use a suitable level shifter or a divider with verified margin before connecting. See the [HC-SR04 interface guidance](https://gpiozero.readthedocs.io/en/stable/api_input.html#distancesensor).

Both LEDs share ground on pin 39. The buzzer module uses pin 14 for ground. Confirm the active-high trigger and off bias during boot and after release.

```mermaid
flowchart LR
  subgraph Proposed["UNVERIFIED · proposed connections only"]
    P5["5 V"] --> US["Ultrasonic module"]
    T["BCM23"] -->|TRIG| US
    US -->|ECHO| Shift["Verified 3.3 V interface"] --> E["BCM24"]
    B["BCM18"] --> Load["Active buzzer I/O"]
    P3 --> Load --> Ground["Common GND"]
    L["BCM20"] --> RL["220 Ω"] --> LED["Red LED"] --> Ground
    G["BCM21"] --> RG["220 Ω"] --> GL["Green LED"] --> Ground
    P3["3.3 V"] --> V["Digital vibration modules"]
    V --> V1["BCM22"]
    V -. optional .-> V2["BCM25"]
    US --- Ground
    V --- Ground
  end
```

PCS validates unique BCM assignments, range and agreement with the configured inventory before opening a chip. The map reserves VIB2 even when omitted. IOC skips its diagnostic read when disabled. Hardware presence cannot be inferred from a low input or a valid configuration.

## Configuration cross-check

Phase 2.6 compared all six requested BCM values with [gpio_assignments and PIN_TABLE](../mcd/config.py). **No conflicts**. These are source constants. Changing an environment variable cannot remap a signal. Check the configuration without acquiring any pins.

```bash
MCD_SIMULATE=1 .venv/bin/python -c 'from mcd import config as c; c.validate_gpio(); print(c.gpio_assignments())'
```

| USB peripheral | BCM / header | Direction and power | Selection |
| --- | --- | --- | --- |
| Seeed XIAO S3 · A | None | Bidirectional USB data, rated USB supply | Registry or MESHTASTIC_PORT when sole modem |
| Heltec Wireless Paper · B | None | Bidirectional USB data, rated USB supply | MESHTASTIC_PORT |
| Compatible additional board or Heltec V3 candidate | None | Bidirectional USB via supported board interface | Registry for extra nodes, MESHTASTIC_PORT for replacement |
| Optional XBee3 | None | Bidirectional USB through compatible regulated adapter | ZIGBEE_PORT |

Use a powered hub within its current budget when required. Use only a board's rated USB input with a data cable. Verify 5 V USB input support separately from logic levels. Never route USB power to a bare radio's logic pins or join independent supply rails. See [component checks](HARDWARE_INTEGRATION.md#component-checks).
