"""D7 read-only query endpoints and exports (web layer).

Query functions return ``(http_status, dict)`` like the rest of ``web/api.py``. Exports return
``(http_status, {"body": bytes_or_text, "filename": ..., "content_type": ...})`` so the view can send
them as files.

Two rules here: web may import only rte, app, sim and diag (AGENTS.md §4), and no export may carry a
secret value — every text goes through ``diag.redact()`` with the values read from the environment.
"""

from __future__ import annotations

import json
import os

from app import node
from diag import DIAG_tQuery, export_csv, export_jsonl, export_meta, export_text, export_zip, redact
from rte import RTE_tModeState

from . import api

# Environment variables that hold secrets (same names as the MCD config; literals so web stays thin).
SECRET_ENV = ("MESH_HMAC_KEY", "DJANGO_SECRET_KEY", "DASHBOARD_TOKEN")

KINDS = ("events", "packets", "sensor", "vibration")


def secret_values():
    """Values of the known secret variables, for redaction only — never returned to a client."""
    return [os.environ.get(name, "") for name in SECRET_ENV]


def meta(extra=None):
    """The header every export carries: time, mode and git commit."""
    base = export_meta(mode=RTE_tModeState()["mode"])
    base.update(extra or {})
    return base


# --------------------------------------------------------------------------- queries

def logs_query(params):
    """GET /api/logs/ — level, logger, q, since_id, limit."""
    limit = min(int(params.get("limit", 200) or 200), 1000)
    rows = DIAG_tQuery("events", limit, level=params.get("level") or None,
                       logger=params.get("logger") or None, q=params.get("q") or None,
                       since_id=params.get("since_id") or None,
                       within_seconds=_seconds(params.get("within")))
    return 200, {"kind": "events", "count": len(rows), "rows": rows, "meta": meta()}


def packets_query(params):
    """GET /api/packets/ — radio, direction, result, limit."""
    limit = min(int(params.get("limit", 200) or 200), 1000)
    rows = DIAG_tQuery("packets", limit, radio=params.get("radio") or None,
                       direction=params.get("direction") or None,
                       result=params.get("result") or None,
                       within_seconds=_seconds(params.get("within")))
    return 200, {"kind": "packets", "count": len(rows), "rows": rows, "meta": meta()}


def sensor_history(params):
    """GET /api/sensors/history/ — the last N seconds of samples (D3 history)."""
    seconds = _seconds(params.get("seconds")) or 60
    limit = min(int(params.get("limit", 200) or 200), 1000)
    rows = DIAG_tQuery("sensor", limit, within_seconds=seconds)
    return 200, {"kind": "sensor", "seconds": seconds, "count": len(rows), "rows": rows,
                  "vibration": DIAG_tQuery("vibration", limit, within_seconds=seconds), "meta": meta()}


def _seconds(value):
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


# --------------------------------------------------------------------------- exports

def export(kind, params):
    """One export by kind: logs.txt, logs.jsonl, packets.csv, sensors.csv, tests.json, bundle.zip.

    The URL keeps the dot, so a kind may arrive as ``logs.txt`` or ``logs_txt``; both work.
    """
    kind = kind.replace("_", ".")
    limit = min(int(params.get("limit", 200) or 200), 1000)
    header = meta({"level": params.get("level") or None, "result": params.get("result") or None})
    secrets = secret_values()

    if kind == "logs.txt":
        body = export_text("events", limit, header, secrets)
    elif kind == "logs.jsonl":
        body = export_jsonl("events", limit, header, secrets)
    elif kind.endswith(".csv") and kind[:-4] in RING_OF:
        body = export_csv(RING_OF[kind[:-4]], limit, header, secrets)
    elif kind == "tests.json":
        body = tests_json(header, secrets)
    elif kind == "bundle.zip":
        return 200, {"body": bundle_zip(limit, header, secrets), "filename": "avs-bundle.zip",
                     "content_type": "application/zip", "meta": header}
    else:
        return 404, {"error": "unknown export kind", "kinds": list(EXPORT_KINDS)}

    for value in secrets:
        if value and len(value) >= 4 and value in body:
            return 500, {"error": "export refused: a secret value is still present"}
    return 200, {"body": body, "filename": kind, "content_type": "text/plain", "meta": header}


EXPORT_KINDS = ("logs.txt", "logs.jsonl", "packets.csv", "sensors.csv", "tests.json", "bundle.zip")
TEST_NAMES = list(api.TESTS)
# export name -> ring name
RING_OF = {"logs": "events", "packets": "packets", "sensors": "sensor", "vibration": "vibration"}


def tests_json(header, secrets):
    """The last test report: component tests and D5 job results, as JSON."""
    report = {"meta": header,
              "component_tests": sorted(TEST_NAMES),
              "results": node.NODE_tTestResults(),
              "events": [redact(row["message"], secrets) for row in DIAG_tQuery("events", 200, logger="jobs")]}
    return json.dumps(report, indent=2, sort_keys=True)


def bundle_zip(limit, header, secrets):
    """CSVs of every ring plus the system snapshot (D6), in one zip."""
    import io
    import zipfile

    from web import system

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for kind in KINDS:
            archive.writestr("%s.csv" % kind, export_csv(kind, limit, header, secrets))
        snapshot = json.dumps(system.system(), indent=2, sort_keys=True)
        archive.writestr("system.json", redact(snapshot, secrets))
    return buffer.getvalue()
