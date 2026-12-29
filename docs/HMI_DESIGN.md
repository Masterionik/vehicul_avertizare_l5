# Driver and engineering interfaces

Driver Mode is read-only. The forward obstacle and bands represent a single front reading. The numeral disappears when unavailable. The label changes immediately and only the bands interpolate. Reduced motion disables the transition. A local impact takes priority over proximity. The separate remote pane shows the sender, type, source, verification and hold. Outputs are commands with no feedback channel.

```mermaid
flowchart LR
  Echo[Front sample] --> PRX --> Local[Local banner]
  Edges --> IMP --> Local
  RX[Validated incoming alert] --> ALR --> Remote[Remote pane]
  PRX --> ALR
  IMP --> ALR
  ALR --> Commands[LED and buzzer]
```

```mermaid
stateDiagram-v2
  [*] --> NoData
  NoData --> Valid: fresh sample
  Valid --> NoData: missing echo or stale
  Valid --> Fault: confirmed sensor fault
  Fault --> Valid: recovery
  state Valid {
    [*] --> Clear
    Clear --> Caution: 120 cm example
    Caution --> Warning: 60 cm example
    Warning --> Danger: 20 cm example
    Danger --> Clear: 300 cm recovery
  }
```

These example distances exercise the three-sample confirmation and recovery margin in app/prx.py. A connection loss invalidates the displayed readings. A remote hold is independent of this state machine. See [Driver captures](screenshots/phase3d/).

Engineering uses the existing offline CSS tokens and SVG icons. The rail wraps on smaller displays. Tables scroll within their container. Settings stores compact panel spacing in this browser. Demo names and positions are shared by the worker. Profile changes use a restart.
