"""IOC layer: maps logical channels to MCD (buzzer, LED, distance sensor, vibration inputs).

Output channels are written with IOC_vSetOutputPort. Input channels are read with the
IOC_u16Get* / IOC_u8Get* functions. Unknown channels and invalid values are ignored.
"""

from mcd import config
from mcd import pcs
from mcd import ultrasonic

IOC_CH_BUZZER = 0x0001
IOC_CH_LED = 0x0002
IOC_CH_GREEN_LED = 0x0003
IOC_CH_DISTANCE = 0x0010       # input channel: ultrasonic sensor
IOC_CH_VIBRATION = 0x0020      # input channel: vibration sensors

IOC_DISTANCE_INVALID = ultrasonic.US_DISTANCE_INVALID

_IOC_MAP = {
    IOC_CH_BUZZER: config.GPIO_BUZZER,
    IOC_CH_LED: config.GPIO_LED,
    IOC_CH_GREEN_LED: config.GPIO_GREEN_LED,
}


def gpio_disabled():
    return config.gpio_disabled()


RUNTIME_RESOURCE = "/run/avs-runtime"


def acquire_runtime():
    from mcd import ownership
    if not config.forces_simulation():
        return ownership.acquire(RUNTIME_RESOURCE)


def IOC_vInit():
    """Initialize the sensors: ultrasonic pins and the edge counters of the vibration inputs."""
    # A shutdown write can lazily initialize PCS before the runtime owns it.
    if pcs._initialized and pcs.PCS_bIsSimulated() and config.forces_hardware() and not (
            config.gpio_disabled() or config.simulate_gpio()):
        IOC_vDeinit()
    pcs.PCS_vInit()
    ultrasonic.US_vInit()
    for pin in config.vibration_pins():
        pcs.PCS_vConfigEdgeCounter(pin)


def IOC_vDeinit():
    """Switch the outputs off and release the sensors and the GPIO driver."""
    if not pcs._initialized:
        return
    for pin in _IOC_MAP.values():
        pcs.PCS_vSetOutputGpio(pin, 0)
    ultrasonic.US_vDeinit()
    pcs.PCS_vDeinit()


def IOC_vSetOutputPort(channel, value):
    """Map MCU channel to the correct GPIO pin. Unknown or invalid values are ignored."""
    if not isinstance(channel, int) or channel not in _IOC_MAP:
        return
    if type(value) is not int or value not in (0, 1):
        return
    pcs.PCS_vSetOutputGpio(_IOC_MAP[channel], value)


def IOC_u16GetDistanceCm():
    """Distance in cm (2-400) from the ultrasonic sensor, IOC_DISTANCE_INVALID (0xFFFF) if invalid."""
    if config.gpio_disabled():
        return IOC_DISTANCE_INVALID
    return ultrasonic.US_u16ReadDistanceCm()


def IOC_u8GetDistanceStatus():
    """1 if the last distance measurement was valid, else 0."""
    return 1 if ultrasonic.US_bLastReadValid() else 0


def IOC_u8GetDistanceReadStatus():
    """Last distance read status: VALID, NO_TARGET or FAULT (see RTE constants)."""
    if config.gpio_disabled():
        return ultrasonic.US_READ_FAULT
    return ultrasonic.US_u8GetLastReadStatus()


def IOC_mode_forces_simulation():
    """True when the mode itself forces simulation, whatever the hardware is (D4)."""
    return config.forces_simulation() or config.simulate_radios()


def IOC_vSetMode(mode):
    """Runtime simulation-mode override (D4). Invalid mode is ignored; None clears the override."""
    try:
        config.set_mode_override(mode)
    except ValueError:
        pass


def IOC_tModeState():
    """Mode, its source and the sensors subsystem state (D4).

    In Hardware mode nothing falls back silently: a part that cannot run is reported ``offline``
    with the reason. ``{"mode", "source", "subsystems": {"sensors": {"state", "reason"}}}``.
    """
    mode = config.simulation_mode()
    hw_reason = pcs.hw_reason()
    if config.simulate_gpio():
        state, reason = "simulated", "mode forces simulation" if config.forces_simulation() else "SIMULATED GPIO override"
    elif config.gpio_disabled():
        state, reason = "disabled", "GPIO wiring not enabled"
    elif hw_reason is None:
        state, reason = "real", "GPIO enabled, sensor wiring unverified"
    elif config.forces_hardware():
        state, reason = "offline", hw_reason
    else:
        state, reason = "simulated", "hardware not available (%s)" % hw_reason
    return {"mode": mode, "source": config.mode_source(),
            "subsystems": {"sensors": {"state": state, "reason": reason}}}


def IOC_tLastMeasurement():
    """Echo time in us and measurement time in ms of the last distance read (diagnostics history, D3)."""
    return ultrasonic.US_tLastMeasurement()


def IOC_tGpioChip():
    """GPIO chip facts for /api/system/ (D6): chips under /dev, the one in use, its label."""
    import glob
    import os
    found = [int(name[8:]) for name in sorted(map(os.path.basename, glob.glob("/dev/gpiochip*")))
             if name.startswith("gpiochip") and name[8:].isdigit()]
    chip = pcs.active_chip
    return {"found": found, "in_use": chip,
            "label": pcs.active_label,
            "available": pcs.hw_available(), "reason": pcs.hw_reason()}


def pin_table():
    return [dict(row, enabled=row["bcm"] in config.vibration_pins()
                 if row["signal_name"].startswith("VIB") else True)
            if "bcm" in row else dict(row) for row in config.PIN_TABLE]


def IOC_tPinLevels():
    """Level of every GPIO pin in config.PIN_TABLE (the diagnostics pin snapshot, D3); non-GPIO
    rows are skipped."""
    levels = {}
    for row in pin_table():
        pin = row.get("bcm")
        if pin is None or not row["enabled"]:
            continue
        levels[row["signal_name"]] = pcs.PCS_u8GetGpio(pin)
    return levels


def IOC_u16GetVibrationEdges():
    """Edges counted on all vibration inputs since the previous call (the count is consumed)."""
    pins = config.vibration_pins()
    for pin in pins:
        pcs.PCS_vConfigEdgeCounter(pin)      # idempotent: also covers a missing IOC_vInit
    return min(0xFFFF, sum(pcs.PCS_u16GetEdgeCount(pin, True) for pin in pins))


def IOC_u8GetVibrationState():
    """Current raw level of the vibration inputs: 1 if any input is high, else 0."""
    for pin in config.vibration_pins():
        pcs.PCS_vConfigEdgeCounter(pin)
        if pcs.PCS_u8GetGpio(pin) == 1:
            return 1
    return 0


# ------------------------------------------------------------------ simulation support
def IOC_bIsSimulated():
    """True when the sensors and GPIO run in simulation (no real hardware behind them)."""
    return bool(pcs.PCS_bIsSimulated())


def IOC_vSimSetDistanceCm(distance_cm):
    """Simulation only: set the distance returned by the ultrasonic sensor. Ignored on real hardware."""
    if IOC_bIsSimulated():
        ultrasonic.US_vSimSetDistanceCm(distance_cm)


def IOC_vSimInjectVibrationEdges(count):
    """Simulation only: add `count` edges to the first vibration input. Ignored on real hardware."""
    if type(count) is not int or count < 0 or not IOC_bIsSimulated():
        return
    pins = config.vibration_pins()
    if pins:
        pcs.PCS_vConfigEdgeCounter(pins[0])
        pcs.PCS_vSimInjectEdges(pins[0], count)
