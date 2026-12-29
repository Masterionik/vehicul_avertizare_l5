"""Ultrasonic driver: HC-SR04 compatible distance sensor on top of PCS.

Wiring: TRIG = GPIO23, ECHO = GPIO24 (ECHO is a 5 V signal: 1 kOhm in series, then 2 kOhm to GND,
so the Pi pin sees about 3.3 V). Sensor VCC = 5 V.

Single-shot measurement:
  1. TRIG high for >= 10 us (busy wait on time.perf_counter_ns), then low.
  2. Wait for ECHO to go high (timeout 30 ms: no sensor / no echo -> invalid).
  3. Measure how long ECHO stays high (timeout 30 ms -> invalid).
  4. distance_cm = echo_us / 58, valid range 2-400 cm, anything else is invalid.

Invalid results are reported as US_DISTANCE_INVALID (0xFFFF) and US_bLastReadValid() is False.

Timing jitter: the pulse is timed by polling the pin from Python on a non-real-time OS, so the
result jitters by about +-1-2 cm (one GPIO read costs some microseconds, 1 cm = 58 us of echo time,
and the scheduler can delay the loop). Filtering is done by the application (PRX debounce).

Simulation (MCD_SIMULATE=1 or no GPIO): the sensor returns a settable distance (default 300 cm).
The driver is thread-safe: measurements are serialized with a lock.
"""
from collections import deque
import threading
import time

from . import config, pcs

US_DISTANCE_INVALID = 0xFFFF
US_MIN_CM = 2
US_MAX_CM = 400
US_SIM_DEFAULT_CM = 300

US_TRIGGER_PULSE_NS = 12_000         # >= 10 us required by the sensor
US_TIMEOUT_NS = 30_000_000           # 30 ms (echo of 400 cm = 23.3 ms)
US_MEDIAN_READS = 3                  # hardware: median of this many echo times, to cut CPU jitter
_US_PER_CM = 58
_recent_echoes = deque(maxlen=US_MEDIAN_READS)

# Read status (see US_u8GetLastReadStatus): what kind of measurement the last one was.
US_READ_VALID = 0                    # a real echo inside the range
US_READ_NO_TARGET = 1                # no echo / out of range: normal "no target", not a fault
US_READ_FAULT = 2                    # impossible echo or driver error

_lock = threading.RLock()
_initialized = False
_simulated = True
_sim_distance = US_SIM_DEFAULT_CM    # None = "no echo"
_last_valid = False
_last_status = US_READ_NO_TARGET     # before the first measurement: no target yet

# Pin access used by the real measurement; replaceable by tests (see _use_backend).
# "edge" is the kernel edge wait: callable(pin, timeout_ns) -> timestamp_ns or None.
_io = {"write": pcs.PCS_vSetOutputGpio, "read": pcs.PCS_u8GetGpio, "now": time.perf_counter_ns, "edge": None}


def _use_backend(write, read, now_ns, edge=None):
    """Tests only: replace the pin access and force the hardware (non-simulated) code path."""
    global _initialized, _simulated
    with _lock:
        _recent_echoes.clear()
        _io.update(write=write, read=read, now=now_ns, edge=edge)
        _simulated = False
        _initialized = True


def _restore_backend():
    _io.update(write=pcs.PCS_vSetOutputGpio, read=pcs.PCS_u8GetGpio, now=time.perf_counter_ns, edge=None)


def US_vInit():
    """Initialize the sensor pins (idempotent). TRIG starts low, ECHO is an input."""
    global _initialized, _simulated
    with _lock:
        if _initialized:
            return
        _simulated = pcs.PCS_bIsSimulated()
        if not _simulated:
            pcs.PCS_vSetOutputGpio(config.GPIO_US_TRIG, 0)
            pcs.PCS_vConfigInput(config.GPIO_US_ECHO)
        _initialized = True


def US_vDeinit():
    """Release the sensor and reset the simulation state (TRIG is left low)."""
    global _initialized, _simulated, _sim_distance, _last_valid, _last_status, _last_echo_us, _last_measure_ms
    with _lock:
        if _initialized and not _simulated:
            _io["write"](config.GPIO_US_TRIG, 0)
        _restore_backend()
        _recent_echoes.clear()
        _initialized = False
        _simulated = True
        _sim_distance = US_SIM_DEFAULT_CM
        _last_valid = False
        _last_status, _last_echo_us, _last_measure_ms = US_READ_NO_TARGET, None, 0.0


def US_bIsSimulated():
    with _lock:
        return _simulated if _initialized else pcs.PCS_bIsSimulated()


def US_vSimSetDistanceCm(distance_cm):
    """Simulation only: set the distance the sensor "sees". None = no echo. Invalid values are ignored.

    Values outside 2-400 cm are accepted: they model an out-of-range target and read as invalid.
    """
    global _sim_distance
    if distance_cm is not None and (not isinstance(distance_cm, int) or isinstance(distance_cm, bool)
                                    or not 0 <= distance_cm < US_DISTANCE_INVALID):
        return
    with _lock:
        _sim_distance = distance_cm


def _to_distance_cm(echo_us):
    cm = int(round(echo_us / _US_PER_CM))
    return cm if US_MIN_CM <= cm <= US_MAX_CM else US_DISTANCE_INVALID


def _kernel_edge_available():
    """True if lgpio can wait for an edge here (the polling loop is the fallback when it cannot)."""
    lgpio = getattr(pcs, "lgpio", None)
    wait = getattr(lgpio, "gpio_wait_for_edge", None) if lgpio is not None else None
    return wait is not None and pcs._handle is not None


def _kernel_edge(pin, timeout_ns, falling=False):
    """Kernel timestamp of the next edge on a pin, or None if lgpio cannot do it here.

    Uses lgpio.gpio_wait_for_edge when the installed lgpio has it (the name must be confirmed on
    the Pi, see docs/hardware.md); without it the caller falls back to the polling loop.
    """
    lgpio = getattr(pcs, "lgpio", None)
    wait = getattr(lgpio, "gpio_wait_for_edge", None) if lgpio is not None else None
    if wait is None or pcs._handle is None:
        return None
    try:
        event = wait(pcs._handle, pin, lgpio.FALLING_EDGE if falling else lgpio.RISING_EDGE, timeout_ns // 1000)
    except Exception:
        return None
    if not event:
        return None
    stamp = event[1] if isinstance(event, (list, tuple)) and len(event) > 1 else event
    return int(stamp)


def _measure_echo_us():
    """One trigger + echo timing on the real pins. Returns (echo high time in us, read status).

    Status is US_READ_NO_TARGET when nothing answers within the timeout (the normal case on an
    open road) and US_READ_FAULT when the echo line cannot be a real measurement: already high
    before the trigger, or still high at the timeout. Uses kernel edge timestamps when available
    (the polling loop is only a fallback), so the measurement does not depend on how fast Python
    can read the pin.
    """
    write, read, now = _io["write"], _io["read"], _io["now"]
    trig, echo = config.GPIO_US_TRIG, config.GPIO_US_ECHO
    edge_fn = _io.get("edge") or (_kernel_edge if _kernel_edge_available() else None)
    if read(echo) == 1:        # cannot be a real echo: the line is stuck high
        return None, US_READ_FAULT
    write(trig, 0)
    write(trig, 1)
    t0 = now()
    while now() - t0 < US_TRIGGER_PULSE_NS:
        pass
    write(trig, 0)
    if edge_fn is not None:
        rise = edge_fn(echo, US_TIMEOUT_NS)
        if rise is None:
            return None, US_READ_NO_TARGET       # no echo inside the timeout: no target
        fall = (_kernel_edge(echo, US_TIMEOUT_NS, falling=True) if edge_fn is _kernel_edge
                else edge_fn(echo, US_TIMEOUT_NS))
        if fall is None or not 0 < fall - rise <= US_TIMEOUT_NS:
            return None, US_READ_FAULT           # echo stuck high until the timeout
        return (fall - rise) / 1000.0, US_READ_VALID
    # No kernel edge available here: fall back to the polling loop.
    t0 = now()
    while read(echo) == 0:                       # wait for the rising edge
        if now() - t0 > US_TIMEOUT_NS:
            return None, US_READ_NO_TARGET       # no echo inside the timeout: no target
    rise = now()
    while read(echo) == 1:                       # measure the high time
        if now() - rise > US_TIMEOUT_NS:
            return None, US_READ_FAULT           # echo stuck high until the timeout
    return (now() - rise) / 1000.0, US_READ_VALID


def _median(values):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


_last_echo_us = None
_last_measure_ms = 0.0


def US_u16ReadDistanceCm():
    """Distance in cm (2-400) or US_DISTANCE_INVALID (no echo / out of range).

    Trigger once per 100 ms runtime step so the sensor can recover between pulses.
    Use the latest valid echo until the rolling median window is full. Invalid
    readings immediately clear the window. Simulation returns the supplied value.

    The read status (US_u8GetLastReadStatus) separates "no target" from a fault: an impossible
    echo (already high, or stuck high until the timeout) or a driver exception is FAULT; no echo
    inside the timeout or a distance out of range is NO_TARGET. A FAULT sample wins over the
    other samples of the median.
    """
    global _last_valid, _last_status, _last_echo_us, _last_measure_ms
    with _lock:
        US_vInit()
        started = _io["now"]()
        echo_us = None
        try:
            if _simulated:
                cm = US_DISTANCE_INVALID if _sim_distance is None else _sim_distance
                status = US_READ_NO_TARGET
                if cm != US_DISTANCE_INVALID and not US_MIN_CM <= cm <= US_MAX_CM:
                    cm = US_DISTANCE_INVALID
                if cm != US_DISTANCE_INVALID:
                    status = US_READ_VALID
                    echo_us = cm * _US_PER_CM
            else:
                echo_us, status = _measure_echo_us()
                cm = US_DISTANCE_INVALID
                if status == US_READ_VALID:
                    cm = _to_distance_cm(echo_us)
                    if cm == US_DISTANCE_INVALID:
                        status = US_READ_NO_TARGET
                    else:
                        _recent_echoes.append(echo_us)
                        if len(_recent_echoes) == US_MEDIAN_READS:
                            cm = _to_distance_cm(_median(_recent_echoes))
        except Exception:
            # A driver error is never "no target": it is a sensor fault.
            cm, status, echo_us = US_DISTANCE_INVALID, US_READ_FAULT, None
        if status != US_READ_VALID:
            _recent_echoes.clear()
        _last_valid = cm != US_DISTANCE_INVALID
        _last_status = status
        _last_echo_us = echo_us
        _last_measure_ms = round((_io["now"]() - started) / 1_000_000.0, 1)
        return cm


def US_bLastReadValid():
    """True if the last measurement was valid (False before the first one)."""
    with _lock:
        return _last_valid


def US_u8GetLastReadStatus():
    """Status of the last measurement: US_READ_VALID, US_READ_NO_TARGET or US_READ_FAULT."""
    with _lock:
        return _last_status


def US_tLastMeasurement():
    """Details of the last measurement for the diagnostics history (D3): echo high time in us
    (None when there was no echo) and how long the measurement took, in ms."""
    with _lock:
        return {"echo_us": _last_echo_us, "measure_ms": _last_measure_ms}
