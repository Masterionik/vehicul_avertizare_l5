# Alert state machines

All deadlines use monotonic time. The worker samples the rules at a nominal 100 ms cadence. [Integration](HARDWARE_INTEGRATION.md) describes the acquisition budget and data path.

## Sensor availability and proximity

| Observation | State and action |
| --- | --- |
| GPIO disabled | DISABLED, no acquisition or injection |
| Before a sample or after a worker step error | NO_DATA, null distance |
| Sample age ≥500 ms | STALE, null distance. The next update restarts the pending confirmation count |
| No rise or out of range | NO_TARGET immediately, null distance. Three consecutive level-zero candidates release a prior warning |
| Impossible echo or read error | NO_DATA during confirmation. Hold prior level and reset pending count. FAULT after 3000 ms of fault readings |
| Fresh valid reading | VALID, resume distance and trend. Clear fault and no-target flags. Apply normal level confirmation |

Age measures time since acquisition, including unsuccessful reads. Look at `running` first. A stopped runtime or lost connection takes precedence over interpreting cached values. Level zero alone never establishes CLEAR. Missing distance has no numeric marker. The dashboard can retain an existing warning during debounce.

```mermaid
stateDiagram-v2
  [*] --> Held: initial level 0
  Held --> Held: fault or unchanged candidate
  Held --> Pending: different candidate
  Pending --> Pending: changed candidate restarts count
  Pending --> Held: fault or current level
  Pending --> Held: third match commits candidate
```

| Level | Raw distance | Leave toward lower severity |
| --- | --- | --- |
| 3 danger | 2–30 cm | >35 cm |
| 2 warning | 31–80 cm | >85 cm |
| 1 caution | 81–150 cm | >155 cm |
| 0 | 151–400 cm | No lower level |

For a decrease, classify distance minus 5 cm, capped at the current level. Increases use the raw threshold. Direct jumps are possible. The one-second trend uses valid samples only and has no control authority.

## Impact

PCS debounces rising edges within 5 ms per pin. The node shares one consumed sum with diagnostic jobs and IMP. Edges during lockout still contribute to the cumulative counter.

```mermaid
stateDiagram-v2
  [*] --> Armed
  Armed --> Armed: retain events aged at most 300 ms
  Armed --> Held: sum reaches configured minimum
  Held --> Lockout: 2000 ms since declaration
  Lockout --> Armed: 3000 ms since declaration
```

The default minimum is three. At 3000 ms a new count can immediately declare another impact. A high raw vibration level alone cannot declare an impact.

## Alert and output selection

```mermaid
flowchart TD
  Tick["Worker step"] --> Impact{"Impact window?"}
  Impact -->|yes| I["Continuous buzzer and flashing LED"]
  Impact -->|no| Local{"Local level above zero?"}
  Local -->|yes| P["Use local pattern including silent phases"]
  Local -->|no| Remote{"Remote hold active?"}
  Remote -->|yes| R["Remote LED and eligible beeps"]
  Remote -->|no| Test{"Unexpired test request?"}
  Test -->|yes| T["Drive requested channels"]
  Test -->|no| Off["Both off"]
  Stop["Stop, step error or all off"] --> Off
```

An alert cancels manual pulses. An all-off command cancels pending output tests and switches both channels off. A continuing alert can reassert on the next step. Startup requests low. Shutdown attempts both writes even if the first fails. Disabled GPIO has no physical output. Commanded states have no electrical feedback.

### Buzzer and LED timing

```mermaid
gantt
  title First second from each independent pattern onset in milliseconds
  dateFormat HH:mm:ss.SSS
  axisFormat %S.%L
  section Level 1
  Both on          :a, 00:00:00.000, 00:00:00.200
  section Level 2
  Both on          :b, 00:00:00.000, 00:00:00.200
  Both on again    :c, 00:00:00.500, 00:00:00.700
  section Level 3
  Both continuous  :d, 00:00:00.000, 00:00:01.000
  section Impact
  Buzzer on        :e, 00:00:00.000, 00:00:01.000
  LED on           :f, 00:00:00.000, 00:00:00.100
  LED on           :g, 00:00:00.200, 00:00:00.300
  LED on           :h, 00:00:00.400, 00:00:00.500
  LED on           :i, 00:00:00.600, 00:00:00.700
  LED on           :j, 00:00:00.800, 00:00:00.900
  section Remote
  Buzzer on        :k, 00:00:00.000, 00:00:00.150
  Buzzer on again  :l, 00:00:00.300, 00:00:00.450
  LED held         :m, 00:00:00.000, 00:00:01.000
```

Level 1 repeats every 1000 ms, level 2 every 500 ms. A change of level starts its on phase. Impact lasts 2000 ms with LED toggles every 100 ms. ALR evaluates elapsed time without sleeping. Remote beeps use 150 ms slots and are quantized by worker steps. Manual deadlines are 1–2000 ms from request. A very short pulse may expire before the next tick. These are software deadlines, with no hard real-time guarantee.

## Remote alerts and reporting

- An accepted nonzero alert or impact starts a hold of 2500 ms on Zigbee or 12500 ms on LoRa Meshtastic. A new hold, escalation or accepted impact starts two beeps. A lower or equal proximity update during a hold replaces the held level and deadline silently.
- The same node, kind and level within 2000 ms is suppressed across radios. Last receipt still updates. Five distinct recent entries are retained. Clear packets add history without cancelling a hold. Expiry returns to idle. A new alert can beep again.
- SIMULATED remote packets cannot start a real GPIO pattern. Local level ≥2 or impact requests a signed alert at most once per second on Zigbee and once per five seconds on mesh. Impact selects kind 2, level 3. Proximity selects kind 1. Successful local sends increment the minute report. Peer receipt requires separate evidence.
- Deterministic cases are in `tests/test_app.py`, `tests/test_jobs.py`, `tests/test_demo.py` and `tests/test_phase1_5.py`. The [run record](evidence/phase1_5/tests.txt) distinguishes skipped physical checks.
