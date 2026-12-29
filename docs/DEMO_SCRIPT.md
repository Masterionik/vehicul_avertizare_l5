# AVS demonstration · SIMULATED

Allow **5–7 minutes** including narration. The automatic sequence takes about 12 seconds. Use one development worker and the existing virtual environment. Leave physical devices and the service alone. From the project root run

```sh
MCD_SIMULATE=1 MCD_HW_TESTS=0 MCD_GPIO_ENABLED=0 MCD_RADIO_SIMULATE=1 AVS_IMPACT_MIN_EDGES=3 NODE_AUTOSTART=1 DJANGO_DEBUG=1 .venv/bin/python manage.py runserver 127.0.0.1:8000 --noreload
```

Open [Driver Mode](http://127.0.0.1:8000/) and [Simulation](http://127.0.0.1:8000/simulation/) in separate tabs. Use Firefox fullscreen on the presentation screen. Confirm **Running**, **SIMULATED** and both **SIMULATED LINK** labels. Authorize through Settings → Access if required. Leave the mode unchanged. The system only issues warnings.

## Walkthrough

| Step | Operator action | Expected screen or evidence |
| --- | --- | --- |
| 1 | In Simulation choose **Reset scenario**. Show Driver Mode. | After the next acquisition, VALID, 300 cm, CLEAR, Remote None. |
| 2 | Choose **Start demo** and switch immediately to Driver Mode. | 120 cm, CAUTION. |
| 3 | Let the generator advance. | 80 cm, WARNING. |
| 4 | Keep the instrument visible. | 30 cm, DANGER. |
| 5 | Wait for six injected edges. | IMPACT takes priority for about two seconds. The final step restores 300 cm. Check the five results in Simulation. |
| 6 | Choose **No target**. | NO TARGET, NO DATA and a dash. There is no numeric zero range. |
| 7 | Choose **Recover**. | Fresh 300 cm, CLEAR. |
| 8 | Queue V2 danger on LoRa Meshtastic. Wait for Remote L3. Queue V3 warning on the same simulated link. | Remote L2 replaces L3. Overview lists both sources. A queue acknowledgement alone does not establish receipt. |
| 9 | After showing both entries, reset the scenario. Open Radio Lab → **Signed loopback**. | A SIMULATED signed reply and message ID appear. Inspect the packet records. RF remains BLOCKED. |
| 10 | Open Hardware Lab. Use **Read distance** and a 500 ms LED pulse while clear. | Check sample age, source, pin mapping and commanded state. The pulse request is bounded. Hardware-only jobs remain disabled. |
| 11 | Open Validation. Run component tests once. Wait for results. | Inspect each actual outcome. The RTE component is a signal check. SIMULATED cannot certify physical actuation. Export tests separately. |
| 12 | In Diagnostics filter events and inspect packet records. Open Validation → **Evidence bundle**. | Save the ZIP containing event, packet, sensor, vibration and system records. Preserve the separate tests JSON. |

For a slower presentation, apply **120, 80 and 30** using the numeric field, then inject six edges. The manual Warning and Danger presets use 60 and 20 cm. Allow three agreeing samples per level and 5 cm release hysteresis. The impact threshold in this command is three edges in 300 ms.

## Repeat and recover

- Reset scenario stops an active demo, removes held and pending simulated alerts, clears impact stimulus and restores the 300 cm input. Wait for VALID and Remote L0 before starting again. The generator still aborts on a remote alert. Reset first even if the hold has expired.
- An interrupted demo is logged as FAIL with the existing stop reason. Reset clears the current step display. Export prior results before rerunning a check because Validation keeps the latest result per name. Cumulative counts and bounded diagnostic history survive the reset.
- If reset is refused, wait for any other job to finish and check that all subsystems are simulated. For CONNECTION LOST or RUNTIME STOPPED, check the terminal. If necessary stop only your development worker with Ctrl+C and run the same command again. A process restart loses in-memory evidence.
- Finish with Ctrl+C after exporting. No USB, RF or GPIO test is required for this presentation.
