# Hardware integration · Raspberry Pi 5

Start with the [proposed pin map](GPIO_PIN_MAPPING.md) and [acceptance gates](BREADBOARD_ACCEPTANCE_CHECKLIST.md). The design assumes a compatible ultrasonic module, one active buzzer, **one** warning LED and digital vibration inputs. The teammate's assembly remains unverified. Only warning outputs are in scope.

## Safe development

Activate the existing venv from the repository root. Keep the service stopped when starting a separate development worker. The following session uses SIMULATED GPIO and radios.

```sh
source .venv/bin/activate
export MCD_SIMULATE=1 MCD_HW_TESTS=0 MCD_GPIO_ENABLED=0 DJANGO_DEBUG=1
python -m mcd.test
python -m rte.test
python manage.py test -v 2
python manage.py check
python manage.py runserver 127.0.0.1:8000 --noreload
```

Use the [Phase 1 Node runner](testing.md#phase-1-verification) when Node is unavailable. The [API contract](API_CONTRACT.md) covers authorization, lab controls and result polling. With default settings, run the five-step SIMULATED demo. It uses 120, 80 and 30 cm, six edges, then a valid 300 cm clear sample. Separately inject distance 0 for no echo, then 50 cm for recovery. A simulated loopback checks signed packets locally.

| Setting | Effect |
| --- | --- |
| `MCD_SIMULATE=1` | Forces global simulation at boot. Runtime mode changes remain available through the existing confirmed API |
| `MCD_GPIO_ENABLED=0` | In auto or hardware mode, skip GPIO acquisition and refuse pulses. Keep this setting while wiring is unknown |
| `MCD_GPIO_ENABLED=sim` | Use SIMULATED sensors and actuators independently of radio selection |
| `MCD_RADIO_SIMULATE=1` | Select SIMULATED default application radio links independently of GPIO. Leave external device connections and the standalone pair tool unused |
| `MCD_GPIO_ENABLED=1` | Physical GPIO opt-in outside global simulation, only after electrical sign-off. Auto can fall back to simulation. Check source on every run |
| `MCD_HW_TESTS=1` | Enables physical smoke tests and implicitly enables GPIO if its setting is absent. Leave at 0 during development |
| `AVS_IMPACT_MIN_EDGES` | Integer 1–65535 at startup, default 3. A higher threshold can invalidate the demo's six-edge stimulus |

## Hardware and software interaction

```mermaid
flowchart LR
  S["ECHO and vibration"] --> M["MCD · PCS and ultrasonic"]
  M --> I[IOC] --> R[RTE]
  T["SCHED · 100 ms"] --> R
  R --> N["Node worker · PRX and IMP"]
  N --> A["ALR"] --> R
  R --> I --> M --> O["TRIG, buzzer and two LEDs"]
  R <--> D["SDC · radio links"]
  N --> H["Signal snapshot and history"] --> W["Dashboard and Hardware Lab"]
  W --> Q["Commands and pulse requests"] --> N
```

## Ultrasonic acquisition

```mermaid
flowchart TD
  Start["Read request"] --> Mode{"GPIO mode"}
  Mode -->|disabled| Skip["Node skips acquisition"]
  Mode -->|SIMULATED| Range{"2 to 400 cm?"}
  Mode -->|hardware| Idle{"ECHO low?"}
  Idle -->|no| F["FAULT"]
  Idle -->|yes| Trigger["TRIG high for at least 12 µs then low"]
  Trigger --> Rise{"Rise within 30 ms?"}
  Rise -->|no| NT["NO_TARGET"]
  Rise -->|yes| Fall{"Fall within 30 ms?"}
  Fall -->|no| F
  Fall -->|yes| Three{"Three pulse widths?"}
  Three -->|no| Idle
  Three -->|yes| Convert["Median µs divided by 58 and rounded"] --> Range
  Range -->|yes| V["VALID"]
  Range -->|no| NT
```

A measurement exception yields FAULT. The driver uses an edge wait when available and polling otherwise. A missing edge ends the read early. Three pairs of 30 ms waits give a conservative 180 ms wait budget plus overhead. Linux scheduling can delay a step. Validate trigger spacing, kernel edge support and actual cadence on the returned module before relying on timing. The API maps invalid current readings to null. The raw RTE sentinel is 65535.

## Sensor-to-radio flow

```mermaid
sequenceDiagram
  participant N as Node worker
  participant R as RTE
  participant A as PRX and IMP
  participant L as ALR
  participant S as SDC
  N->>R: Consume edge count once and read distance
  N->>A: Share count with jobs and update local signals
  N->>L: Level, impact, distance
  L->>R: Drain up to eight alerts per radio
  L->>R: Write buzzer and LED commands
  opt Level at least 2 or impact and period due
    L->>R: Request alert
    R->>S: Forward permitted requests
    S-->>N: SIMULATED signed send or blocked physical send via RTE and ALR
  end
  N->>N: Update history and report counters
```

See [state rules](ALERT_STATE_MACHINES.md) for rate limits. The existing [radio gates](RADIO_IMPLEMENTATION.md) still apply. Physical Zigbee and LoRa Meshtastic application sends are blocked. No USB handshakes or RF trials were repeated.

## Component checks

**PHYSICAL HARDWARE NOT VERIFIED.** Obtain model numbers and datasheets for the actual ultrasonic sensor, active buzzer module and vibration boards before physical activation. Confirm the LED rating and polarity. Photograph the unpowered assembly and compare each net with the [header table and connection diagram](GPIO_PIN_MAPPING.md). Module labels and electrical measurements take precedence over assumed pin order. Stop on any mismatch.

After electrical sign-off, compare `gpiodetect` with `python -c 'from mcd import pcs; print(pcs._resolve_gpiochip())'`. On Pi 5 require the pinctrl-rp1 number. Resolve a mismatch via MCD_GPIOCHIP before starting. Check `MCD_VIB2` against the fitted assembly. Use [profile C](RUN_PROFILES.md) for supervised Hardware Lab checks. Maintain a means to isolate power. Live acquisition can start warnings immediately.

| Component and purpose | Individual procedure and expected observation | Stop and inspect if unexpected |
| --- | --- | --- |
| LEDs · visual warning | With a clear target beyond 150 cm, green stays on. Select Red LED pulse for 300 ms. Red should replace green briefly while the buzzer stays off | BCM20 red, BCM21 green, separate 220 Ω resistors, both cathodes to ground on pin 39 |
| Active buzzer · audible warning | Request Buzzer pulse for 300 ms while clear. Confirm one tone and silence on expiry. Compare both outputs with commands and cancel with outputs off | BCM18 → I/O, pin 1 → VCC, pin 14 → ground. Verify active-high operation |
| VIB1 · impact | Tap only the first module. Observe digital changes and increasing vibration_edges_total. Three rising edges in 300 ms should trigger IMPACT for 2 s followed by rearming at 3 s from declaration | Verify 3.3 V DO to BCM22, ground, idle polarity, threshold adjustment and mounting. Avoid analog output |
| VIB2 · optional coverage | With MCD_VIB2=1 tap only the second module after lockout. Inspect its pin separately and confirm combined count increases. Repeat with VIB1 still | Check DO to BCM25 and supply. Disable when absent. Shared counts alone cannot identify the source |
| Ultrasonic · proximity | Check TRIG at BCM23 and the protected return at BCM24. Use Read distance at 50 and 100 cm. Expect VALID readings near the reference, then an unavailable reading for a missing echo | Verify supply, trigger threshold, target alignment, echo timing and level conversion. A stuck high return can yield FAULT |

Use the [checklist](BREADBOARD_ACCEPTANCE_CHECKLIST.md) for the full series. An alert can interrupt a burst job. With a fixed target, use consecutive acquired rows from `/api/sensors/history/` when needed. Preserve invalid rows and count them separately. Never suppress warning logic for a measurement. A displayed command is not actuator feedback.

### Communication connections

```mermaid
flowchart LR
  Pi[Pi USB] --- Hub[Powered USB hub]
  Hub --- B[Wireless Paper B · modem]
  Hub --- A[XIAO S3 A · registry]
  Hub -. optional .- C[Compatible Meshtastic USB board]
  Hub -. optional .- D[Regulated XBee adapter] --- X[XBee3]
```

Use the [USB table](GPIO_PIN_MAPPING.md#configuration-cross-check) and [radio procedure](RADIO_CONFIGURATION_GUIDE.md). Check B by itself in D, then A by itself in D with its own path. Require the correct reported model and a distinct ID for each. Check both in E. Repeat the single-board check before adding any replacement. Resolve power, ownership and protocol errors before further work. Keep physical RF blocked.

For the optional XBee3, confirm the adapter provides the required module voltage and logic conversion. After separate approval, with AVS stopped, use the actual identified adapter in a serial terminal at 9600 baud, 8N1, transparent mode. Respect the configured command guard silence before and after `+++` without a newline. Require OK, then `ATVR` with carriage return for a firmware response and `ATCN` with carriage return to exit. If command mode fails, stop before sending further characters. Check mode, guard time, baud and ownership. Record serial verification only if observed. One module cannot demonstrate Zigbee peer reception.
