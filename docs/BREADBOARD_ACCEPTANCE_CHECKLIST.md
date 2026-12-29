# Breadboard acceptance · BLOCKED

No physical step was run in Phase 1.5. Stop at the first discrepancy. Record operator, date, board revision, component models, photo, settings, measurements and pass or failure for each gate. Keep the service stopped and disconnect power before wiring changes.

## 1. Teammate handoff and electrical review

- [ ] Compare the actual assembly to the [proposed mapping](GPIO_PIN_MAPPING.md). Identify the supply rails, common ground, module pinouts, LED count, active polarities and logic levels. Resolve discrepancies before connecting.
- [ ] Check continuity and isolation with power removed. Verify 330 Ω LED resistance and polarity, buzzer voltage and current, NPN orientation, 1 kΩ base resistance, off bias and protection diode. No direct buzzer drive.
- [ ] Check ECHO protection with the Pi input disconnected. Verify divider values with a meter and the high level under operating conditions with suitable equipment. A meter average of a short pulse cannot prove its peak is safe. Confirm a maximum of 3.3 V at every GPIO input before attachment.
- [ ] Confirm vibration modules use 3.3 V logic. Disable VIB2 when absent. Missing VIB1 requires explicit review before impact acceptance.

## 2. Pi readiness

- [ ] Confirm Raspberry Pi OS, system-site-packages venv, lgpio and dialout/gpio access. Compare `gpiodetect` for pinctrl-rp1 with `python -c "from mcd import pcs; print(pcs._resolve_gpiochip())"`. Resolve discrepancies via `MCD_GPIOCHIP`.
- [ ] Confirm a single worker, correct header orientation and no conflicting assignments. Use SIMULATED radios during GPIO checks. Enable physical GPIO only with sign-off and a safe means to isolate power.

## 3. Local tests after sign-off only

- [ ] Verify quiet startup, then observe LED and buzzer separately. Measure a 300 ms request, expiry, an all-off cancellation and warning preemption. Confirm rejection above 2000 ms. Record actual timing and scheduler overruns.
- [ ] Tap each fitted module. Compare raw input, edge totals and one-second buckets. Check default three edges within 300 ms, impact hold, lockout and buzzer-induced vibration.
- [ ] At measured 50 cm and 100 cm targets collect 20 consecutive samples each via sensor history (use `ultrasonic_burst` only when no warning is active). Record all values, invalid count, min, max, mean, spread and echo times. Check ±2 cm after settling and PRX debounce. Verify trigger spacing against the module specification.
- [ ] Exercise 30/80/150 cm boundaries and release margins. Remove the target, verify unavailable distance, then restore it. Check recovery and pattern timing against the [state rules](ALERT_STATE_MACHINES.md).
- [ ] Confirm both outputs off after stop and restart. Use controlled simulated exceptions for error-path testing. Never short an input to create a fault.

## 4. Separate communications and service gates

- [ ] Keep physical RF blocked pending the [compatibility checks](RADIO_IMPLEMENTATION.md) and independent authorization. Record separate sender and peer evidence if later cleared.
- [ ] With one XBee, check serial response only under the existing bring-up procedure. Zigbee RF remains unverified.
- [ ] After preceding gates pass, complete the service installation, reboot and stop checks from AGENTS.md section 8. Verify actual off states at boot, stop and GPIO release.

## Phase 3A measurement record

All boxes remain open. Obtain the actual ultrasonic and buzzer datasheets and operator sign-off **before activation**. Use [component checks](HARDWARE_INTEGRATION.md#component-checks) in order. Never accept a skipped or aborted job as a pass. At warning distances an active alert can abort ultrasonic_burst. In that case capture 20 consecutive fresh GPIO samples per settled target from sensor history, retaining invalid rows. Record the acquisition method, raw timing where available and any missing timing evidence.

| Gate | Expected | Observed / evidence | Operator / date / disposition |
| --- | --- | --- | --- |
| Assembly | Models, continuity, ECHO peak and input levels accepted | Pending | Open |
| Pi | Correct chip, exclusive worker, no unexpected output | Pending | Open |
| LED then buzzer | Independent response, cancel, expiry, quiet stop | Pending | Open |
| VIB1 then fitted VIB2 | Rising edges and hold observed separately | Pending | Open |
| 50 cm | 20 samples, settled 48–52 cm | Pending | Open |
| 100 cm | 20 samples, settled 98–102 cm | Pending | Open |
| Recovery | No echo, return to VALID, stop and release off | Pending | Open |

Keep radio acceptance separate. Check each [USB assignment and compatibility gate](RADIO_CONFIGURATION_GUIDE.md), then optional XBee serial. For service acceptance use the [installer through Bash](INSTALLATION_GUIDE.md#optional-deployment-after-acceptance) because the checkout scripts are non-executable. Record reboot and stop behavior independently.
