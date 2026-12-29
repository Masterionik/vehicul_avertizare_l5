# Phase 3A · USB verified, RF blocked

Baseline ef9e332 on feature/avs-finalization. The owner authorized software work before RF acceptance, with GPIO disabled. No firmware, radio settings, service installation or RTE contract changed.

[Both boards](evidence/phase3a/inventory.md) reported the expected IDs and firmware over separate leased USB sessions. The primary channel names and configured key bytes differ. Physical bands, antenna specifications and effective radiated power remain unconfirmed. See the [Romanian operating checks and proposed configuration](RADIO_CONFIGURATION_GUIDE.md#phase-3a--romania). Obtain hardware evidence, verify compliance and request approval before changing either board.

[Firefox and trial record](evidence/phase3a/browser.md) includes five screenshots. T1–T4 remain blocked. No AVS test transmission was requested. The dashboard rejects physical sends and displays direct serial observations as unverified. It has no transmit-enabled startup option. Higher levels remain SIMULATED because the signed alert format cannot identify test traffic. Driver Mode retains NO DATA with disabled sensors.

[Launch commands](RUN_PROFILES.md#phase-3a) cover simulation and two-node manual readiness inspection. The local simulation server was restarted after checks. [Regression evidence](evidence/phase3a/regression.md) records the initial environment issue and corrected results. The browser exercised isolated simulated text in both directions and authenticated simulated CLEAR using the development key. Provision a private HMAC key before any eventual physical signed trial.
