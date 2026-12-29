# Hybrid demonstration protocol

**Phase 3D.1 RF acceptance BLOCKED on 28 December 2026.** Both protocol sessions matched AVS_TEST. Fresh independent frequency observations were unavailable. The nominal center for slot 1 and the zero override fields do not satisfy the operator observation step. [Phase 3C broadcast results](PHASE_3C_REPORT.md) remain historical evidence.

Use the [bench prerequisites](REAL_LORA_TESTING.md) and [launcher](RUN_PROFILES.md). Both boards share one Pi. Firmware may transmit independently of AVS. Only proceed on the approved bench with the responsible operator present.

## Phase 3D.2 · Simulation Studio

Open Simulation Studio on the existing worker. Check **SIMULATED sensors and GPIO** and each transport label. REAL indicates the configured radio path. Connection status alone does not prove RF delivery.

- Apply 60 cm and wait for WARNING, then 20 cm for DANGER. Inject six vibration edges and check IMPACT. Reset to 300 cm. Start or step through Approach obstacle, Collision or the five-step demonstration. An incoming remote alert interrupts the five-step demonstration.
- Hybrid reset clears local stimuli and restores virtual peers. It preserves physical sessions, unread radio packets and remote holds. Wait for an active remote alert to clear before starting the five-step demonstration.
- Radio loss and recovery change only V2 or V3 availability. Queue alert and remote scenarios require a SIMULATED transport. With two physical transports these controls are disabled. Use the Simulation profile for both virtual routes.
- Check Radio Lab throughout. Studio actions must create no physical submissions, even during an authorized session. Only the supervised procedure below sends a current sample.

## Supervised Radio Lab trial

1. Check for an existing hybrid worker first. Use the existing owner if running. Otherwise launch hybrid. In Settings enter the existing private dashboard token. Confirm SIMULATED sensors and outputs. In Radio Lab verify both protocol identities and the AVS_TEST match. Stop on mismatch. Keep Driver Mode open in a second window.
2. Select sender A, monitor B and leave Broadcast selected. All private channel members can receive. Direct remains a separate choice with historical NO_CHANNEL failures.
3. Expand **Hybrid** and apply 60 cm. Wait for a stable SIMULATED WARNING. Leave **Sign current proximity** off for the text trial. Applying distance alone must produce no RF trial.
4. Expand **Authorize**. Enter the independently observed frequency in Hz and actual configured TX power in dBm for each board. Review and explicitly confirm operating conditions. The [review form](screenshots/phase3d1/authorization-1280x800.png) groups observations by board and requires all four fields. A missing observation blocks the trial. A pre-existing file release must be resolved separately.
5. The local session permits up to four submissions over 60 seconds. First leave **Sign current proximity** off, select TEXT and confirm a single unique broadcast. Verify the decoded text on the opposite receiver before proceeding. Recheck the stable sample, enable signing and select WARNING. Confirm **Send real RF alert** once. The server rechecks the live sample, source, requested severity, both links, readbacks and private channel before using a rotating single-use ticket. Failure consumes a released attempt. No automatic retry occurs.
6. Expect SUBMITTED, then RF VERIFIED only on an exact independent callback within 30 seconds. Check HMAC, source, receiver, packet ID, distance and latency in history. Routing ACK is separate. A timeout is inconclusive about propagation. Stop on an unexpected result.
7. For CLEAR apply 300 cm and wait for CLEAR. Keep the same source, select CLEAR and confirm once. Verify the callback and remote panel separately. For natural expiry repeat WARNING and wait at least 12.5 seconds after reception without another send. The remote panel should become idle. Local severity remains independent.
8. Compare Radio Lab with Event Center for the same source, destination, timestamps, packet ID and outcome. Record the measured callback delay and HMAC result from Radio Lab. Keep text, WARNING, CLEAR and the expiry trial within the four-send budget. If time runs out, pause for renewed review. Never resend a pending or inconclusive submission.
9. Cancel the session. Cancellation prevents future releases and cannot recall an already submitted frame. Repeat with B as sender only after renewed review. Stop the worker and check ownership as in the run guide.

The one-use file procedure remains available for legacy test packets. The current-sample path requires the supervised session. Session audit and pair rows are bounded in memory. Record observations before shutdown. A new process starts with no browser session authorization.

```mermaid
sequenceDiagram
  participant Operator
  participant Pi as Pi runtime
  participant A as XIAO
  participant B as Heltec
  participant Driver
  Operator->>Pi: SIMULATED distance
  Pi->>Pi: RTE sampling, PRX confirmation and ALR outputs
  Operator->>Pi: Confirm one session trial
  Pi->>A: USB signed proximity frame in AVS1 text envelope
  A-->>B: Physical LoRa Meshtastic broadcast
  B->>Pi: Independent USB callback
  Pi->>Pi: Correlate bytes, identities, port, time and HMAC
  Pi->>Driver: RTE and ALR remote hold or CLEAR
```
