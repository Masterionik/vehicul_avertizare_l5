# AVS radio operation

## Ownership and defaults

Use the Pi's local filesystem and one runtime. In hardware or auto mode, RTE initialization reserves a process lease via IOC. Each AVS opener takes a nonblocking Linux flock keyed by the resolved path before opening the device. The lease stays held during connection and close. A crashed process loses its descriptors. The lock files under /tmp remain in place. AVS peers must share this directory. Pyserial and the installed Meshtastic serial adapter also request exclusive access. Advisory locks cannot exclude an unrelated program that ignores them. Check fuser and the service first.

Legacy default tty names are display hints. Ambiguity, unresolved fallback and conflicting assignments block opening. A generic FTDI adapter needs explicit ZIGBEE_PORT confirmation. The CP210x by-id rule identifies a modem candidate only. Use MESHTASTIC_PORT to select the intended device. Leave MCD_GPIO_ENABLED=0 during radio development. An unwired chip conveys no distance information.

```mermaid
flowchart TD
    UI[Django request] --> Q[Runtime command queue]
    Q --> R[RTE or device registry]
    R --> S[SDC link]
    S --> L[MCD canonical path lease]
    U[MCD USB driver] --> L
    P[Pair diagnostic] --> S
    L -->|busy| B[Reject open]
    L -->|acquired| E[Exclusive serial session]
    E --> C[Close then release]
```

## Two USB sessions

A dedicated diagnostic can own both devices. In the runtime trial the Pi modem used B and the registry used A. Both links filter Meshtastic callbacks by interface identity. A successful handshake establishes local protocol readiness. The device record lists cached peers by count only.

```mermaid
flowchart LR
    Host[Pi] --> M[RTE modem B]
    Host --> D[Registry link A]
    M -->|USB| B[Wireless Paper]
    D -->|USB| A[XIAO S3]
    A -. RF blocked pending verification .-> B
```

```mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> DISABLED: selection rejected
    DISCONNECTED --> SIMULATED: simulation selected
    DISCONNECTED --> CONNECTING: reserve and open
    CONNECTING --> READY: live handshake
    CONNECTING --> ERROR: open fails or deadline expires
    ERROR --> CONNECTING: bounded runtime retry
    CONNECTING --> Closing: cancel
    READY --> Closing: stop or lost session
    Closing --> DISCONNECTED: join and release
    SIMULATED --> DISCONNECTED: stop
```

The runtime modem retries failed opens up to three attempts with two and four second delays. Zigbee retries use the same cap. Registry connections are explicit requests. A pending open cannot publish after cancellation. Teardown waits for the underlying library worker, so a stalled third-party close can delay shutdown. Serial initialization uses the installed library's ten-second protocol timeout. A blocked runtime join prevents replacement.

## Modes and evidence

Run from the root with the venv active. For the inspection command below, set A and B to the full by-id paths in [the transcript](evidence/phase1/usb.txt), with the application stopped and both ports free.

```sh
MCD_SIMULATE=auto MCD_GPIO_ENABLED=0 python -m sdc.radio_pair "$A" "$B"
```

### A · Real LoRa Meshtastic RF

**Blocked on this pair.** Only after independent verification of both physical variants, permitted local operation, airtime budget, matching primary channel settings and keys, an operator may supply --verified-region with the confirmed region and --direction AB, BA or both. The flag is an operator attestation. Software also compares reported metadata. No region or settings are changed. Select --text for a text probe. Omitting it selects a signed clear-level AVS frame using the existing packet format. Use a provisioned MESH_HMAC_KEY. The selected direction determines the unicast destination. Both directions use one probe each, separated by at least 60 seconds. No automatic repeats. Generic dashboard and automatic Meshtastic sends remain blocked outside this verified diagnostic.

```mermaid
sequenceDiagram
    participant H as Pair diagnostic
    participant A as Sending board
    participant B as Independent receiving board
    H->>A: Unicast text or signed AVS bytes
    A-->>H: Local packet ID
    A-->>B: LoRa RF if compatible
    B-->>H: Separate USB callback
    H->>H: Check IDs, direction, payload, port and time
```

The receiver must match the sender, destination, packet ID, port and payload inside the observation window. MQTT-marked events are excluded. The host verifies received alert bytes and measures elapsed time from API invocation to callback, including USB and software overhead. Signal metrics are nullable. A local return or timeout leaves peer_rx false. Mocked tests exercise these branches without claiming physical delivery.

### B · USB serial bridge

```mermaid
sequenceDiagram
    participant A as Board A
    participant H as Pi host
    participant B as Board B
    A-->>H: USB identity and configuration
    B-->>H: Independent USB identity and configuration
    H->>H: Place A identity in B session inbox
    H->>H: Place B identity in A session inbox
```

The broker copies a device-reported ID into the opposite host session's bounded inbox with a fresh record ID. It never consumes the inbox as a relay input. The stock API provides no incoming-radio injection in this workflow. Neither board receives the copied record. There is no fabricated RX, retransmission or RF fallback.

### C · SIMULATED

```mermaid
sequenceDiagram
    participant J as Runtime job
    participant S as SIMULATED sender
    participant P as SIMULATED peer
    J->>S: Allocate deterministic test ID
    S->>P: Signed request through memory
    P->>P: Validate request and sequence
    P->>S: Signed reply with paired ID
    S-->>J: Correlated result
```

Loopback uses isolated links and the normal signer, replay checks and Zigbee framing. Scripted V2/V3 alerts use in-memory queues only. Legacy SIM_V2_PORT and SIM_V3_PORT overrides no longer permit RF. Script delivery indicates queue insertion only. The runtime rejects transmissions to physical links when local sensor data is simulated or disabled.

## Deployment boundary

Use [radio identification, replacement and operator checks](RADIO_CONFIGURATION_GUIDE.md) before the procedures above. The pair tool creates explicit physical links and requires two distinct paths. The application radio simulation override does not isolate this diagnostic. The [comparison code](../sdc/radio_pair.py) checks region, preset, enabled channel metadata, preset use and operator-supplied region. Frequency slot, physical module band, antenna suitability and secret equality require independent confirmation. Startup settings cannot replace these gates.

## Phase 3A

The dashboard uses the owner queue for read-only inventory and one synchronous isolated test per POST. Each test opens and closes two in-memory Meshtastic links and uses the existing signed alert and replay checks. Simulated TX and RX share a local UUID. Latency measures host processing only. No simulated test feeds operational sensors or alerts.

The serial callback copies direct A/B observations to a lock-protected bounded history without draining the operational queue. Foreign interfaces and third-party destinations are excluded. Observations remain UNVERIFIED, including MQTT and valid HMACs. A valid signature alone establishes neither freshness nor RF provenance. The CLI pair matcher separately checks endpoints, packet ID, port, payload, monotonic arrival and MQTT exclusion. It reports a host request timestamp, test ID and failure reason. No CLI acceptance was attempted. The AVS wire frame lacks a test discriminator, so no bench event is forwarded to Driver Mode.
