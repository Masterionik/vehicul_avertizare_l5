"""DIAG: the diagnostics backend. In-memory rings + rotating files, read by the web API.

Only ``diag`` may write to ``data/logs/`` and ``data/rings/`` (AGENTS.md section 4). It does not
import any other project layer; the layers that want to record something call a DIAG function:

    app/node.py   -> DIAG_vLog(...)            every event, INFO or WARNING
    sdc/packets.py-> DIAG_vRecordPacket(...)   one packet in the ring
    sched         -> DIAG_vRecordStepTime(...)  step duration and slow steps

The rings are bounded deques (never grow past their limit), so memory stays flat on a long run.
Files rotate: ``LOG_MAX_BYTES`` per file, ``LOG_KEEP_FILES`` kept, oldest dropped.

Access control lives in the web layer, not here: ``DIAG_TOKEN_ENV = "DASHBOARD_TOKEN"`` is the name
of the environment variable the views use (see D8).
"""

import collections
import json
import logging
import logging.handlers
import os
from datetime import datetime, timezone

# ------------------------------------------------------------------ configuration
LOG_MAX_BYTES = 1_000_000        # size of one log file before it rotates (prompt D1: 1 MB)
LOG_KEEP_FILES = 3               # how many rotated files are kept (prompt D1: x 3)
LOG_RING_MAX = 2000              # last records kept in memory (the API reads these)
LOG_FILE_NAME = "avs.log"        # prompt D1: the rotating file is logs/avs.log

RING_MAX = {"packets": 500, "sensor": 6000, "vibration": 600, "events": LOG_RING_MAX}
VIBRATION_BUCKET_S = 1           # one bucket per second for the vibration history
SENSOR_HISTORY_S = 600           # D3: 10 minutes of samples at 100 ms per step

DIAG_TOKEN_ENV = "DASHBOARD_TOKEN"

DATA_DIR = os.environ.get("AVS_DATA_DIR", "data")


def data_dir():
    """The data dir of the running process, read at call time so a test can point it elsewhere."""
    return os.environ.get("AVS_DATA_DIR", DATA_DIR)

_rings = {name: collections.deque(maxlen=RING_MAX[name]) for name in RING_MAX}
_step_time = {"last_ms": 0.0, "max_ms": 0.0, "slow_steps": 0, "steps": 0, "total_ms": 0.0}
_SLOW_STEP_MS = 100.0            # D3: a step slower than its nominal 100 ms is a slow step
_pins = {}                       # cached pin snapshot (D3), refreshed by the runtime thread

log = logging.getLogger("avs.diag")
_root = logging.getLogger()
_next_id = 0


def _next_event_id():
    global _next_id
    _next_id += 1
    return _next_id


def next_record_id():
    """Shared id counter for the rings (D2 packets, D3 sensor and vibration)."""
    return _next_event_id()


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


# ----------------------------------------------------------------------------- paths
def _logs_dir():
    return os.path.join(data_dir(), "logs")


def _rings_dir():
    return os.path.join(data_dir(), "rings")


def log_files():
    """Current log file plus the rotated ones, newest first."""
    if not os.path.isdir(_logs_dir()):
        return []
    names = [n for n in os.listdir(_logs_dir()) if n.startswith(LOG_FILE_NAME)]
    return _sorted_rotations(names)


def _sorted_rotations(names):
    def key(name):
        suffix = name[len(LOG_FILE_NAME):].lstrip(".")
        return (int(suffix) if suffix.isdigit() else 0, name)
    return sorted(names, key=key, reverse=True)


# ----------------------------------------------------------------------------- logging (D1)
def setup_logging():
    """Attach the rotating file handler (and the memory ring it fills) to the root logger.

    Every project logger propagates here, so one handler keeps the last LOG_RING_MAX records of all
    of them. Nothing is printed on the console: the handler only writes the rotating file. Safe to
    call twice: the handler is added once. Called from ``web/apps.py`` when Django starts. Returns
    the handler, so a test can remove it again.
    """
    if getattr(_root, "_avs_diag", False):
        handler = _root._avs_diag_handler
        if handler not in _root.handlers:
            _root.addHandler(handler)
        return handler
    os.makedirs(_logs_dir(), exist_ok=True)
    handler = _RotatingFileHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    _root.addHandler(handler)
    _root.setLevel(logging.INFO)
    _root._avs_diag = True
    _root._avs_diag_handler = handler
    return handler


class _RotatingFileHandler(logging.FileHandler):
    """FileHandler that rotates at LOG_MAX_BYTES and keeps LOG_KEEP_FILES files."""

    def __init__(self, path=None):
        super().__init__(path or os.path.join(_logs_dir(), LOG_FILE_NAME), encoding="utf-8")
        self.start_path = self.baseFilename
        self.ring = _rings["events"]

    def emit(self, record):
        try:
            entry = {"id": _next_event_id(), "time": _now_iso(), "level": record.levelname,
                     "logger": record.name, "message": record.getMessage()}
            self.ring.append(entry)
            if len(self.ring) > LOG_RING_MAX:
                del self.ring[:len(self.ring) - LOG_RING_MAX]
            if os.path.exists(self.baseFilename) and os.path.getsize(self.baseFilename) >= LOG_MAX_BYTES:
                self._rotate()
            super().emit(record)
        except Exception:                 # logging must never break the runtime
            pass

    def _rotate(self):
        base = self.start_path
        for i in range(LOG_KEEP_FILES, 0, -1):                # the oldest rotated file is dropped
            src = "%s.%d" % (base, i)
            if os.path.exists(src):
                target = "%s.%d" % (base, i + 1)
                if i == LOG_KEEP_FILES:
                    os.remove(src)                            # more than LOG_KEEP_FILES backups
                else:
                    os.replace(src, target)
        os.replace(base, base + ".1")
        self.close()
        self.stream = open(base, "a", encoding="utf-8")
        self.baseFilename = os.path.abspath(base)


def DIAG_vLog(text, level="INFO", logger=None):
    """Record one line: the memory ring and the rotating file. Called by every layer."""
    target = log if logger is None else logging.getLogger(logger)
    target.log(logging.getLevelName(level), text)
    return _rings["events"][-1] if _rings["events"] else None


def DIAG_vSetLevel(level):
    """Change the level of the project loggers at runtime (D1: INFO / DEBUG)."""
    levelno = logging.getLevelName(level) if isinstance(level, str) else int(level)
    _root.setLevel(levelno)
    log.setLevel(levelno)
    return levelno


def DIAG_tLevel():
    return logging.getLevelName(_root.level)


def DIAG_lEvents(limit=LOG_RING_MAX, level=None, logger=None, q=None, since_id=None):
    """Recent recorded lines, newest first.

    Filters: ``level`` (INFO or WARNING), ``logger`` (the project logger name), ``q`` (substring of the
    message), ``since_id`` (only records with a bigger id). The dashboard's level filter uses
    ``level="WARNING"`` and still works, so these are additive.
    """
    entries = list(_rings["events"])
    if level:
        entries = [e for e in entries if e["level"] == level]
    if logger:
        entries = [e for e in entries if e["logger"] == logger]
    if q:
        needle = q.lower()
        entries = [e for e in entries if needle in e["message"].lower()]
    if since_id is not None:
        entries = [e for e in entries if e["id"] > int(since_id)]
    return list(reversed(entries[-limit:]))


# ----------------------------------------------------------------------------- rings
def _record(name, entry):
    entry.setdefault("id", next_record_id())
    entry.setdefault("time", _now_iso())
    _rings[name].append(entry)
    if len(_rings[name]) > RING_MAX[name]:
        del _rings[name][:len(_rings[name]) - RING_MAX[name]]
    return entry


def DIAG_vRecordPacket(entry):
    """One packet in the ring (D2): TX or RX, with the result of the send or the decode."""
    return _record("packets", entry)


def DIAG_lPackets(limit=RING_MAX["packets"], radio=None, direction=None):
    entries = list(_rings["packets"])
    if radio:
        entries = [e for e in entries if e.get("radio") == radio]
    if direction:
        entries = [e for e in entries if e.get("direction") == direction]
    return list(reversed(entries[-limit:]))


def DIAG_vRecordSensor(entry):
    """One sensor sample in the history (D3)."""
    return _record("sensor", entry)


def DIAG_lSensor(limit=RING_MAX["sensor"]):
    return list(reversed(list(_rings["sensor"])[-limit:]))


def DIAG_vRecordVibration(edge_count, state, now_s=None, source=None):
    """One 1 s bucket of the vibration history (D3)."""
    bucket = {"time": datetime.now(timezone.utc).isoformat() if now_s is None else now_s,
             "edges": edge_count, "state": state}
    if source:
        bucket["source"] = source
    return _record("vibration", bucket)


def DIAG_lVibration(limit=RING_MAX["vibration"]):
    return list(reversed(list(_rings["vibration"])[-limit:]))


def DIAG_vRecordPinSnapshot(levels):
    """Cache the level of every GPIO pin (D3). Called by the runtime thread, read by /api/system/."""
    _pins.clear()
    _pins.update(levels)
    return dict(_pins)


def DIAG_tPins():
    """Cached pin snapshot: signal name -> level (PCS_PIN_INVALID for an invalid pin)."""
    return dict(_pins)


def DIAG_vRecordStepTime(duration_ms):
    """Duration of one runtime step; a step slower than SLOW_STEP_MS is counted (D3)."""
    _step_time["last_ms"] = round(duration_ms, 1)
    _step_time["max_ms"] = max(_step_time["max_ms"], _step_time["last_ms"])
    _step_time["steps"] += 1
    _step_time["total_ms"] = round(_step_time["total_ms"] + duration_ms, 1)
    if duration_ms > _SLOW_STEP_MS:
        _step_time["slow_steps"] += 1
    return _step_time


def DIAG_tStepTime():
    return dict(_step_time)


def DIAG_vReset():
    """Empty the rings (used by the tests and by the dashboard's clear action)."""
    global _next_id
    for ring in _rings.values():
        ring.clear()
    _next_id = 0
    _step_time.update({"last_ms": 0.0, "max_ms": 0.0, "slow_steps": 0, "steps": 0, "total_ms": 0.0})
    _pins.clear()


# ----------------------------------------------------------------------------- exports (D7)
def DIAG_tQuery(kind, limit=200, level=None, logger=None, q=None, since_id=None,
               radio=None, direction=None, result=None, within_seconds=None):
    """Rows of one ring as dicts: events, packets, sensor, vibration (D7 filters).

    Packets accept ``radio``, ``direction`` and ``result`` (ok, bad_crc, no_key); events accept
    ``level``, ``logger``, ``q`` and ``since_id``; ``within_seconds`` keeps only rows whose recorded
    time is inside the last N seconds.
    """
    if kind == "events":
        rows = DIAG_lEvents(limit, level, logger, q, since_id)
    elif kind == "packets":
        rows = DIAG_lPackets(limit, radio, direction)
        if result:
            rows = [e for e in rows if e.get("result") == result]
    elif kind == "sensor":
        rows = DIAG_lSensor(limit)
    elif kind == "vibration":
        rows = DIAG_lVibration(limit)
    else:
        return []
    if within_seconds is not None:
        cutoff = datetime.now(timezone.utc).timestamp() - float(within_seconds)
        kept = []
        for row in rows:
            try:
                stamp = datetime.fromisoformat(str(row.get("time", "")))
            except ValueError:
                continue
            if stamp.timestamp() >= cutoff:
                kept.append(row)
        rows = kept
    return rows


def git_commit():
    """Short hash of the running checkout from .git/HEAD, or None (used by every export header)."""
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".git")
    head = os.path.join(root, "HEAD")
    try:
        with open(head, encoding="utf-8") as handle:
            line = handle.read().strip()
    except OSError:
        return None
    if line.startswith("ref: "):
        ref = os.path.join(root, *line[5:].split("/"))
        try:
            with open(ref, encoding="utf-8") as handle:
                return handle.read().strip()[:7]
        except OSError:
            return None
    return line[:7]


def export_meta(mode="", commit=None):
    """Header every export carries: the time, the mode and the git commit."""
    return {"exported": _now_iso(), "mode": mode or "", "commit": commit or git_commit()}


def export_text(kind, limit=200, meta=None, secrets=None):
    """Plain text lines, newest first, with the export header and redaction (D7)."""
    rows = DIAG_tQuery(kind, limit)
    lines = ["# %s %s %s" % (meta["exported"], meta.get("mode", ""), meta.get("commit") or "-")
             if meta else "# %s" % _now_iso()]
    if kind == "events":
        lines.extend("%s %s %s %s" % (r["time"], r["level"], r["logger"], redact(r["message"], secrets))
                     for r in rows)
    else:
        lines.extend(json.dumps(r, sort_keys=True) for r in rows)
    return "\n".join(lines)


def export_jsonl(kind, limit=200, meta=None, secrets=None):
    lines = [json.dumps(meta, sort_keys=True)] if meta else []
    for row in DIAG_tQuery(kind, limit):
        row = {key: redact(str(value), secrets) for key, value in row.items()}
        lines.append(json.dumps(row, sort_keys=True))
    return "\n".join(lines)


CSV_COLUMNS = {
    "events": ("id", "time", "level", "logger", "message"),
    "packets": ("id", "time", "radio", "direction", "source", "dest", "portnum", "size", "result", "raw_hex"),
    "sensor": ("time", "distance_cm", "valid", "status", "level", "echo_us", "measure_ms"),
    "vibration": ("time", "edges", "state"),
}


def export_csv(kind, limit=200, meta=None, secrets=None):
    columns = CSV_COLUMNS[kind]
    rows = DIAG_tQuery(kind, limit, level=(meta or {}).get("level"), result=(meta or {}).get("result"))
    out = ["# %s %s %s" % (meta["exported"], meta.get("mode", ""), meta.get("commit") or "-")] if meta else []
    out.append(",".join(columns))
    for row in rows:
        out.append(",".join(_csv_value(redact(str(row.get(column, "")), secrets)) for column in columns))
    return "\n".join(out)


def _csv_value(value):
    text = str(value)
    if any(c in text for c in (",", '"', "\n")):
        return '"' + text.replace('"', '""') + '"'
    return text


def export_zip(kinds=("events", "packets", "sensor", "vibration"), limit=200, meta=None, secrets=None):
    """One zip with a CSV per kind; returns bytes."""
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for kind in kinds:
            archive.writestr("%s.csv" % kind, export_csv(kind, limit, meta, secrets))
    return buffer.getvalue()


def read_log_file(name, limit=LOG_RING_MAX):
    """Lines of one rotated log file (the current one is also readable through the ring)."""
    path = os.path.join(_logs_dir(), name)
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as handle:
        lines = handle.read().splitlines()
    return lines[-limit:]


def redact(text, secrets=None):
    """Replace every known secret value in ``text`` by a marker (D6, D7). Never returns the value."""
    for value in secrets or ():
        if value and len(str(value)) >= 4 and str(value) in text:
            text = text.replace(str(value), "[redacted]")
    return text


def ring_stats():
    return {name: len(ring) for name, ring in _rings.items()}
