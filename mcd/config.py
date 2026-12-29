"""MCD configuration: pin mapping, channels and simulation mode."""
import os

# --------------------------------------------------------------- simulation
# MCD_SIMULATE = "auto" (default): real hardware if the library and the device
#                exist, otherwise simulation (running on a PC);
#                "1": forced simulation; "0": forced hardware (error if missing).
SIM_ENV = "MCD_SIMULATE"
VALID_MODES = ("auto", "sim", "hw")
_SIM_VALUES = ("1", "true", "yes", "on", "sim")
_HW_VALUES = ("0", "false", "no", "off", "hw")
_mode_override = None


def set_mode_override(mode):
    """Runtime mode override (D4); None clears it. os.environ is never mutated."""
    global _mode_override
    if mode is None:
        _mode_override = None
        return None
    value = str(mode).strip().lower()
    if value not in VALID_MODES:
        raise ValueError("invalid mode: %r" % (mode,))
    _mode_override = value
    return value


def mode_source():
    """Where the mode comes from now: "runtime" or "env"."""
    return "runtime" if _mode_override else "env"


def simulation_mode():
    return _mode_override or os.environ.get(SIM_ENV, "auto").strip().lower()


def forces_simulation():
    return simulation_mode() in _SIM_VALUES


def forces_hardware():
    return simulation_mode() in _HW_VALUES


def use_simulation(hw_available):
    """Decide whether a driver runs in simulation."""
    if forces_simulation():
        return True
    if forces_hardware():
        return False
    return not hw_available


# --------------------------------------------------------------------- GPIO
PCS_PIN_MIN = 0
PCS_PIN_MAX = 27          # valid range from L3 (BCM numbering)

GPIO_BUZZER = 18          # active-high 3.3 V buzzer module
GPIO_LED = 20             # red LED, 220 ohm resistor
GPIO_GREEN_LED = 21       # green LED, 220 ohm resistor
GPIO_US_TRIG = 23         # HC-SR04 TRIG (3.3 V output is enough to trigger it)
GPIO_US_ECHO = 24         # HC-SR04 ECHO (5 V signal: needs a 1 kOhm + 2 kOhm divider)
GPIO_VIB = (22, 25)       # digital vibration sensors (SW-420 type); the second is optional
OUTPUT_PINS = (GPIO_BUZZER, GPIO_LED, GPIO_GREEN_LED)

VIB2_ENV = "MCD_VIB2"     # "0" = the optional second vibration sensor is not fitted


def vibration_pins():
    """GPIO pins of the vibration sensors that are in use (the second one is optional)."""
    if os.environ.get(VIB2_ENV, "1").strip().lower() in ("0", "false", "no", "off"):
        return GPIO_VIB[:1]
    return tuple(GPIO_VIB)


def pin_number(label):
    """BCM GPIO number of a PIN_TABLE label such as "GPIO18 (pin 12)"; None for a non-GPIO row."""
    text = str(label)
    if not text.startswith("GPIO"):
        return None
    return int(text[4:].split(" ")[0])


# --------------------------------------------------------------------- USB
USB_CH_ZIGBEE = 0         # XBee3 through a USB adapter
USB_CH_MESHTASTIC = 1     # Meshtastic modem (Heltec WiFi LoRa 32 V3)

# Serial port names are NOT stable (/dev/ttyUSB0 depends on the plug order), so the ports are
# identified through /dev/serial/by-id/* (vendor / product strings). Resolution order:
#   1. environment variable (ZIGBEE_PORT / MESHTASTIC_PORT, legacy MCD_ZIGBEE_PORT / MCD_MESHTASTIC_PORT)
#   2. exactly one matching device in /dev/serial/by-id
#   3. the fallback name below (only a last resort)
# If several devices match and nothing selects one, the environment variable is REQUIRED
# and the configuration carries an error message that says so.
_USB_DEFAULTS = {
    USB_CH_ZIGBEE: {"name": "ZIGBEE", "port": "/dev/ttyUSB0", "baud": 9600,
                    "envs": ("ZIGBEE_PORT", "MCD_ZIGBEE_PORT"), "kind": "xbee"},
    USB_CH_MESHTASTIC: {"name": "MESHTASTIC", "port": "/dev/ttyACM0", "baud": 115200,
                        "envs": ("MESHTASTIC_PORT", "MCD_MESHTASTIC_PORT"), "kind": "meshtastic"},
}

SERIAL_BY_ID_DIR = "/dev/serial/by-id"
SERIAL_BY_ID_ENV = "MCD_SERIAL_BY_ID_DIR"      # override of the directory (tests)

# Lower-case substrings of the by-id names. The XBee USB adapters use FTDI chips; the Meshtastic
# boards use Silicon Labs CP210x (Heltec V3), Espressif native USB (e-ink), Seeed nRF52840 (XIAO).
_XBEE_HINTS = ("xbee", "digi", "ftdi", "ft232", "ft231", "ft2232")
_MESHTASTIC_HINTS = ("heltec", "seeed", "xiao", "espressif", "nrf52", "rak", "lilygo", "t-beam",
                     "silicon_labs", "cp210", "ch340", "ch910", "wch", "1a86")
# The Heltec V3 (the Pi's own modem) uses a CP210x bridge: preferred when several boards are plugged.
_MODEM_HINTS = ("cp210", "silicon_labs")


class PortSelectionError(ValueError):
    """Several serial devices match and nothing selects one (set the environment variable)."""


def classify_serial_id(name):
    """Classify a /dev/serial/by-id name: "xbee", "meshtastic" or "unknown"."""
    low = str(name).lower()
    if any(hint in low for hint in _XBEE_HINTS):
        return "xbee"
    if any(hint in low for hint in _MESHTASTIC_HINTS):
        return "meshtastic"
    return "unknown"


def list_serial_devices():
    """USB serial devices from /dev/serial/by-id: [{id, path, realpath, kind}], sorted by id."""
    directory = os.environ.get(SERIAL_BY_ID_ENV, SERIAL_BY_ID_DIR)
    try:
        names = sorted(os.listdir(directory))
    except OSError:
        return []
    out = []
    for name in names:
        path = os.path.join(directory, name)
        out.append({"id": name, "path": path, "realpath": os.path.realpath(path),
                    "kind": classify_serial_id(name)})
    return out


def detect_port(kind):
    """Return the by-id path of the device of this kind, or None if there is none.

    Raises PortSelectionError when the choice is ambiguous.
    """
    candidates = [d for d in list_serial_devices() if d["kind"] == kind]
    if len(candidates) > 1 and kind == "meshtastic":
        preferred = [d for d in candidates if any(h in d["id"].lower() for h in _MODEM_HINTS)]
        if len(preferred) == 1:
            candidates = preferred
    if not candidates:
        return None
    if len(candidates) > 1:
        raise PortSelectionError(
            "%d %s devices found (%s): set the environment variable explicitly"
            % (len(candidates), kind, ", ".join(d["id"] for d in candidates)))
    return candidates[0]["path"]


def usb_channels():
    return tuple(_USB_DEFAULTS)


def usb_config(channel):
    """Return {name, port, baud, source, error} for a channel.

    "source" is "env", "by-id" or "default". "error" is None, or a message when the port is
    ambiguous and must be selected with the environment variable (the port is then the fallback name).
    """
    if channel not in _USB_DEFAULTS:
        raise ValueError("invalid USB channel: %r" % (channel,))
    spec = _USB_DEFAULTS[channel]
    cfg = {"name": spec["name"], "port": spec["port"], "baud": spec["baud"],
           "source": "default", "error": None}
    for env in spec["envs"]:
        value = os.environ.get(env, "").strip()
        if value:
            cfg["port"], cfg["source"] = value, "env"
            return cfg
    try:
        found = detect_port(spec["kind"])
    except PortSelectionError as exc:
        cfg["error"] = "%s: %s (%s)" % (spec["name"], exc, " or ".join(spec["envs"]))
        return cfg
    if found:
        cfg["port"], cfg["source"] = found, "by-id"
    return cfg


# ------------------------------------------------------------ pin mapping table
# Format required by L4: Pin | Signal type | Signal name | Definition
# Types: DOP = digital output, DIP = digital input, COM = communication,
#        PWR = power supply
def gpio_assignments():
    return dict(BUZZER=GPIO_BUZZER, LED=GPIO_LED, GREEN_LED=GPIO_GREEN_LED, US_TRIG=GPIO_US_TRIG,
                US_ECHO=GPIO_US_ECHO, VIB1=GPIO_VIB[0], VIB2=GPIO_VIB[1])


def validate_gpio():
    pins = gpio_assignments()
    used = {}
    for name, pin in pins.items():
        if type(pin) is not int or not PCS_PIN_MIN <= pin <= PCS_PIN_MAX:
            raise ValueError(f"invalid BCM pin for {name}")
        if pin in used:
            raise ValueError(f"duplicate BCM {pin} for {used[pin]} and {name}")
        used[pin] = name
    if pins != {row["signal_name"]: row["bcm"] for row in PIN_TABLE if "bcm" in row}:
        raise ValueError("GPIO mapping disagrees with header inventory")


_HEADER = {18: 12, 20: 38, 21: 40, 23: 16, 24: 18, 22: 15, 25: 22}


def _pin(name, direction):
    bcm = gpio_assignments()[name]
    header = _HEADER[bcm]
    return dict(signal_name=name, signal_type=direction, bcm=bcm, header=header,
                pin=f"GPIO{bcm} (pin {header})", default=0 if direction == "DOP" else None)


PIN_TABLE = [
    {**_pin("BUZZER", "DOP"),
     "definition": "Audible alert: active-high 3.3 V buzzer module I/O"},
    {**_pin("LED", "DOP"),
     "definition": "Red alert LED with a 220 Ohm resistor to GND"},
    {**_pin("GREEN_LED", "DOP"),
     "definition": "Green status LED with a 220 Ohm resistor to GND"},
    {**_pin("US_TRIG", "DOP"),
     "definition": "Ultrasonic sensor TRIG: 10 us trigger pulse"},
    {**_pin("US_ECHO", "DIP"),
     "definition": "Ultrasonic sensor ECHO (5 V signal): 1 kOhm in series, then 2 kOhm to GND "
                   "(voltage divider), so the Pi pin sees about 3.3 V; high time = distance"},
    {**_pin("VIB1", "DIP"),
     "definition": "Vibration sensor 1 (digital output, e.g. SW-420): impact pulses, counted as edges"},
    {**_pin("VIB2", "DIP"),
     "definition": "Optional vibration sensor 2 (digital output): impact pulses, counted as edges"},
    {"pin": "5V (pin 2)", "signal_type": "PWR", "signal_name": "5V",
     "definition": "Supply of the ultrasonic sensor VCC"},
    {"pin": "3V3 (pin 1)", "signal_type": "PWR", "signal_name": "3V3",
     "definition": "Supply of the buzzer and vibration sensor modules (3.3 V logic levels)"},
    {"pin": "GND (pins 6, 14, 39)", "signal_type": "PWR", "signal_name": "GND",
     "definition": "Ultrasonic pin 6, buzzer pin 14, both LEDs pin 39"},
    {"pin": "USB (powered hub)", "signal_type": "COM", "signal_name": "ZIGBEE",
     "definition": "XBee3 Zigbee on a USB adapter, 9600 baud; found through /dev/serial/by-id "
                   "(override: ZIGBEE_PORT)"},
    {"pin": "USB (powered hub)", "signal_type": "COM", "signal_name": "MESHTASTIC",
     "definition": "Heltec WiFi LoRa 32 V3 (LoRa Meshtastic modem), 115200 baud; found through "
                   "/dev/serial/by-id (override: MESHTASTIC_PORT)"},
]


def serial_error(channel, cfg=None):
    """Legacy default names are display hints only, never hardware assignments."""
    cfg = cfg or usb_config(channel)
    if cfg["error"]:
        return cfg["error"]
    if cfg["source"] == "default":
        return "DISABLED: no identified " + cfg["name"]
    if channel == USB_CH_ZIGBEE and cfg["source"] == "by-id":
        if not any(h in os.path.basename(cfg["port"]).lower() for h in ("xbee", "digi")):
            return "DISABLED: confirm adapter with ZIGBEE_PORT"
    for other in usb_channels():
        candidate = usb_config(other)
        if other != channel and candidate["source"] != "default" and (
                os.path.realpath(candidate["port"]) == os.path.realpath(cfg["port"])):
            return "conflicting serial assignments"
    return None


def simulate_gpio():
    return forces_simulation() or os.getenv("MCD_GPIO_ENABLED") == "sim"


def gpio_disabled():
    return not simulate_gpio() and os.getenv("MCD_GPIO_ENABLED", os.getenv("MCD_HW_TESTS", "0")) != "1"


def simulate_radios():
    return os.getenv("MCD_RADIO_SIMULATE") == "1"
