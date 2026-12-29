"""Owner-thread, process-local RF permission. No timer or sensor can submit a trial."""
from collections import deque
from time import monotonic, time
from uuid import uuid4

from sdc import pair_monitor as monitor
from sdc.radio_pair import approved_trial, APPROVAL_SECONDS, APPROVAL

MAX_TRIALS = 4
_audit = deque(maxlen=60)
_active = None


def close(reason="Shutdown"):
    global _active
    if _active:
        _audit.appendleft(dict(time=time(), action=reason))
    _active = None


def _identity(links):
    return tuple((link.expected, link.info()["traffic"]["last_connection"])
                 for link in links if getattr(link, "expected", None) in monitor.IDS.values())


def _check(links, source="A", kind="TEXT", broadcast=True, consume=False):
    if not _active:
        return None
    if monotonic() >= _active["until"]:
        close("Expired")
        return None
    if APPROVAL.exists() or _identity(links) != _active["links"]:
        close("Session changed")
        return None
    if monitor.busy():
        return None
    # A fresh one-use release is scoped to the confirmed request. Never write it to disk.
    release = dict(_active["conditions"], source=source, kind=kind, broadcast=broadcast)
    request = (source, kind, broadcast) if consume else None
    result = approved_trial(links, request, session_release=release)
    if not result:
        close("RF checks failed")
    return result


def status(links):
    ready = bool(_check(links))
    if _active:
        return dict(remaining=_active["remaining"], seconds=max(0, int(_active["until"] - monotonic())),
                    ticket=_active["ticket"], ready=ready)
    return None


def control(params, links):
    global _active
    if params.get("action") == "cancel":
        close("Cancelled")
        return 200, {"cancelled": True}
    status(links)
    for field in ("observed_hz", "tx_dbm"):
        values = params.get(field)
        if not isinstance(values, dict) or any(type(values.get(k)) is not int for k in monitor.IDS):
            return 400, {"error": "Enter observed Hz and dBm for both endpoints."}
    if (params.get("action") != "open" or params.get("confirmed") is not True
            or _active or monitor.busy() or APPROVAL.exists()
            or {label for label, _ in _identity(links)} != set(monitor.IDS.values())):
        return 409, {"error": "Confirm conditions and check both managed sessions and existing releases."}
    _active = dict(remaining=MAX_TRIALS, until=monotonic() + APPROVAL_SECONDS,
                   ticket=uuid4().hex, links=_identity(links),
                   conditions=dict(issued=time(), hardware_erp_airtime_approved=True,
                                   observed_hz=params.get("observed_hz"), tx_dbm=params.get("tx_dbm")))
    if not _check(links):
        return 409, {"error": "RF conditions or live readbacks incompatible."}
    _audit.appendleft(dict(time=time(), action="Opened"))
    return 200, {"opened": True}


def consume(links, params):
    if not _active or params.get("ticket") != _active["ticket"] or params.get("confirm") is not True:
        return None
    sender = _check(links, params["source"], params["kind"], params.get("broadcast") is True, True)
    if sender:
        _active["ticket"] = uuid4().hex
        _active["remaining"] -= 1
        _audit.appendleft(dict(time=time(), action="Released", source=params["source"], kind=params["kind"]))
        if not _active["remaining"]:
            close("Limit reached")
    return sender


def audit():
    return list(_audit)
