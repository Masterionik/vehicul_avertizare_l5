# Firefox bench record · 2026-12-28

Headless Firefox used a fresh profile and a single local development server at a time. The previous simulated server was stopped first. No RF test command was issued.

- Physical USB profile, GPIO disabled. Devices scan identified the XIAO and CP2102. B was the modem. Connect A opened the second session. Radio Lab showed both expected IDs, PROTOCOL READY, automatic slots and INCOMPATIBLE. [Dual USB screenshot](../../screenshots/phase3a/radio-dual-node-ready.png) captured before the history column layout adjustment.
- [Driver Mode](../../screenshots/phase3a/driver-no-data.png) reported NO DATA and DISABLED.
- Isolated [SIMULATED history](../../screenshots/phase3a/radio-packet-monitor-SIMULATED.png) recorded “Bench message” A → B at 14:08:05.645088 UTC, B → A at 14:08:06.648889 UTC and CLEAR A → B at 14:08:07.660443 UTC. CLEAR decoded as sequence 1, kind 1, level 0 and synthetic distance 300 cm. HMAC validated with the development key. Host processing times were 0.064, 0.083 and 0.635 ms respectively. None measures radio latency.
- [Overview](../../screenshots/phase3a/overview-SIMULATED.png) and [Diagnostics](../../screenshots/phase3a/logs-SIMULATED.png) displayed the same SIMULATED CLEAR reception.

| Physical trial | Result | Independent RX |
|---|---|---|
| T1 A → B text | RF BLOCKED | Not run |
| T2 B → A text | RF BLOCKED | Not run |
| T3 A → B signed CLEAR | RF BLOCKED | Not run |
| T4 B → A signed CLEAR | RF BLOCKED | Not run |

No physical test packet IDs, payloads, timestamps, RSSI, SNR, signatures or latency exist. See the [inventory](inventory.md) for missing prerequisites.
