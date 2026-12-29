## Diagnostics backend (Prompt 2, D1–D8)

The diagnostics layer is `diag/`: bounded in-memory rings plus rotating files under `data/`. It imports
no other project layer, so any layer may call it. `web` reaches hardware facts only through `rte`, `app`,
`sim` and `diag` — that is why the GPIO chip facts come from `RTE_tGpioChip()` (which passes them from
`ioc`) instead of `mcd.pcs`. Full details, endpoint tables and exports: [diagnostics.md](diagnostics.md).

### What is kept

| Ring | Size | Fields | Written by |
| --- | --- | --- | --- |
| events | 2000 records | id, time, level, logger, message | the `logging` handler in `diag.setup_logging()`; also `logs/avs.log`, 1 MB × 3 rotations |
| packets | 500 | id, time, radio, direction, source, dest, portnum, size, result, raw_hex | `sdc/alert_link.py` on every TX and RX |
| sensor | 6000 (10 min at 100 ms) | time, distance_cm or null, valid, echo_us, measure_ms | the runtime step (`app/node.py`) |
| vibration | 600 buckets of 1 s | time, edges, level | the runtime step |

Packet results: `ok`, `tx_fail`, `rx_bad_signature`, `rx_bad_format`, `rx_replay` (and `duplicate` for a
repeated sequence). Text messages are recorded too. No log line or export ever contains the HMAC key:
`diag.redact()` replaces every known secret value with `[redacted]`.

Per step the runtime records its duration, the maximum and a count of steps slower than 100 ms, plus a
cached pin snapshot refreshed by the runtime thread.

### Read-only endpoints

| Endpoint | Filters | Returns |
| --- | --- | --- |
| `GET /api/logs/` | `level`, `logger`, `q`, `since_id`, `within`, `limit` | rows + export header |
| `GET /api/packets/` | `radio`, `direction`, `result`, `within`, `limit` | rows + export header |
| `GET /api/sensors/history/` | `seconds` (default 60), `limit` | rows + export header |
| `GET /api/system/` | — | versions, GPIO chip, serial by-id, pins with live levels, runtime thread alive, step stats, mode, redacted env |

Every response carries the same header: `exported` (time), `mode`, `commit` (short git hash).

### Exports (`GET /api/export/<kind>/`)

`logs.txt`, `logs.jsonl`, `packets.csv`, `sensors.csv`, `tests.json`, `bundle.zip`. Each export starts
with the time/mode/commit header, is redacted, and the code refuses to send an export in which a known
secret value is still present. `bundle.zip` contains one CSV per ring plus `system.json`.

### Test jobs (D5)

Hardware tests run in the single runtime thread through `app/jobs.py`: one job at a time, a real alert
aborts a running job, outputs are forced off after every job, and a pulse longer than the cap is refused
instead of executed. A POST to `/api/tests/run/` for a job returns 202 with `status: RUNNING`; the result
appears later in `tests.json`.

### Mode switch (D4)

`POST /api/mode/` with `{mode, confirm: true}` refuses while an alert is active, stops the runtime, forces
outputs off, deinitializes the RTE, applies the override and restarts. `GET /api/mode/` returns the mode,
its source (`runtime` or `env`) and the state of each subsystem with a reason. In Hardware mode nothing
falls back to simulation silently: a missing part is reported `offline`. The boot mode stays `MCD_SIMULATE`.

### Access control (D8)

`DASHBOARD_TOKEN` is optional. Empty: everything stays open, as before. Set: every POST endpoint and every
export needs the token in the `X-Dashboard-Token` header, the `avs_token` cookie or the `token` field of the
body; the comparison is constant time (`hmac.compare_digest`) and the first accepted request sets the
cookie. The read-only query endpoints stay open. The token value is never returned by an API, written to a
log or exported.
