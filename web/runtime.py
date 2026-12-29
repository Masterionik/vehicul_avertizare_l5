"""Decides in which process the single NODE runtime thread starts (Django independent)."""

import os
from pathlib import Path


def should_start_runtime(argv, environ):
    """True only in the process that serves requests.

    * ``manage.py runserver``: only the child of the autoreloader (RUN_MAIN=true) or with --noreload.
    * other ``manage.py`` commands (test, check, collectstatic, ...): never.
    * WSGI servers (gunicorn, mod_wsgi): yes. ``NODE_AUTOSTART=0`` disables it everywhere.
    """
    if environ.get("NODE_AUTOSTART", "1").strip() == "0":
        return False
    if argv and os.path.basename(argv[0]) == "manage.py":
        if len(argv) < 2 or argv[1] != "runserver":
            return False
        return environ.get("RUN_MAIN") == "true" or "--noreload" in argv
    return True


def load_runserver_profile(argv, environ, path=Path(__file__).resolve().parents[1] / ".env"):
    """Read local hardware flags only for runserver. Explicit process settings win."""
    if argv[1:2] != ["runserver"]:
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        key, _, value = line.partition("#")[0].partition("=")
        key = key.strip()
        if key in {"MCD_GPIO_ENABLED", "MCD_SIMULATE", "MCD_RADIO_SIMULATE"}:
            environ.setdefault(key, value.strip())
