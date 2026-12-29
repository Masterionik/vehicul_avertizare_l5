"""GET /api/system/ (D6): what the machine is, as one JSON snapshot.

Layer rule (AGENTS.md §4): web may import only rte, app, sim and diag — not mcd or sdc. So the GPIO
chip facts come through ``rte.RTE_tGpioChip()`` (which ioc exposes), the pin levels through the cached
snapshot in ``diag``, and the serial by-id devices through ``sim.devices``.

Secret values are never returned: a variable whose name contains KEY, SECRET, TOKEN or PASSWORD shows
as ``[redacted]``; only its name and whether it is set.
"""

from __future__ import annotations

import os
import sys

import django
from app import node
from diag import DIAG_tPins, DIAG_tStepTime
from rte import RTE_tGpioChip
from rte.sim_support import pin_table
from .api import mode_state
from sim.devices import list_devices

# Variables this system reads (same names as config.py; literals so web does not import mcd).
ENV_KEYS = ("MCD_SIMULATE", "MCD_VIB2", "MCD_SERIAL_BY_ID_DIR", "DJANGO_SECRET_KEY",
            "DASHBOARD_TOKEN")

DEFAULT_BY_ID_DIR = "/dev/serial/by-id"
SECRET_MARKERS = ("KEY", "SECRET", "TOKEN", "PASSWORD")


def revision():
    import subprocess
    from pathlib import Path
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"],
                                       cwd=Path(__file__).resolve().parents[1],
                                       stderr=subprocess.DEVNULL, timeout=1, text=True).strip()
    except (OSError, subprocess.SubprocessError):
        return None


REVISION = revision()


def versions():
    try:
        import lgpio
        lgpio_version = getattr(lgpio, "__version__", "installed")
    except ImportError:
        lgpio_version = None
    return {"revision": REVISION, "python": sys.version.split()[0], "django": django.get_version(),
            "lgpio": lgpio_version, "platform": sys.platform}


def gpiochip():
    """Chips under /dev, the one in use and its label (through ioc, not mcd)."""
    return RTE_tGpioChip()


def serial_by_id():
    directory = os.environ.get("MCD_SERIAL_BY_ID_DIR", DEFAULT_BY_ID_DIR)
    devices = {}
    for device in list_devices():
        if device.get("by_id"):
            devices[device["by_id"]] = {k: v for k, v in device.items() if k != "by_id"}
    return {"dir": directory, "exists": os.path.isdir(directory), "devices": devices}


def pins():
    """Pin table rows with the live level of every GPIO pin (the cached D3 snapshot)."""
    levels = DIAG_tPins()
    return {"rows": pin_table(), "levels": levels}


def env_redacted():
    """Names this system reads; a secret shows as [redacted], never its value."""
    values = {}
    for key in ENV_KEYS:
        if any(marker in key.upper() for marker in SECRET_MARKERS):
            values[key] = "[redacted]" if os.environ.get(key) else "unset"
        else:
            values[key] = os.environ.get(key, "unset")
    return values


def system():
    """The full snapshot document returned by GET /api/system/."""
    step = DIAG_tStepTime()
    total = step["steps"]
    mode = mode_state()[1]
    return {
        "versions": versions(),
        "gpiochip": gpiochip(),
        "serial_by_id": serial_by_id(),
        "pins": pins(),
        "runtime_thread_alive": node.NODE_bIsRunning(),
        "steps": total,
        "step_time": {"last_ms": step["last_ms"], "max_ms": step["max_ms"],
                      "slow_steps": step["slow_steps"],
                      "avg_ms": round(step["total_ms"] / total, 2) if total else None},
        "mode": mode,
        "env": env_redacted(),
    }
