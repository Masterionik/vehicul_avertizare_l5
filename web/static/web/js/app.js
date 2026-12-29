"use strict";
/* Shared shell: API calls with CSRF, poll with back-off, stale/offline banner, heartbeat, mode pill, toast. */

const CSRF = document.querySelector('meta[name="csrf-token"]').content;
const POLL_MS = 500;
const FETCH_TIMEOUT_MS = 1400;
const STALE_AFTER_MS = 2000;
const BACKOFF_MAX_MS = 4000;
const stateListeners = [];

let lastGood = null;          // last good state payload
let lastOkMs = null;          // timestamp of last successful poll
let connectionLost = false;
let pollTimer = null;
let pollInFlight = false;
let staleTimer;
let consecutiveFailures = 0;
let bannerEl = null;
let reconnectedTimer = null;

async function api(path, method, body, headers = {}) {
  const controller = new AbortController();
  const timer = setTimeout(function () { controller.abort(); }, method === "POST" ? 20000 : FETCH_TIMEOUT_MS);
  const options = { method: method || "GET", headers: { "X-CSRFToken": CSRF, ...headers }, signal: controller.signal };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  try {
    const response = await fetch(path, options);
    let data = {};
    try { data = await response.json(); } catch (e) { return {ok:false,status:response.status,data:{error:"Invalid response"}}; }
    if (response.status === 401) toast("Authorization required. Open Settings → Access.",true);
    return { ok: response.ok, status: response.status, data: data };
  } catch (e) {
    return { ok: false, status: 0, data: {}, error: e.name === "AbortError" ? "timeout" : String(e) };
  } finally {
    clearTimeout(timer);
  }
}

function toast(message, bad) {
  const box = document.getElementById("toast");
  box.textContent = message;
  box.className = "toast" + (bad ? " bad" : "");
  box.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(function () { box.hidden = true; }, 3500);
}

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) { node.textContent = text; }
  if (className) { node.className = className; }
  return node;
}

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", "#i-" + name);
  svg.appendChild(use);
  return svg;
}

function onState(fn) { stateListeners.push(fn); }

const byId = id => document.getElementById(id);
function put(id, value) { byId(id).textContent = value ?? "—"; }
function clockTime(value) {
  return new Date(typeof value === "number" ? value * 1000 : value).toLocaleTimeString("en-GB");
}
function repeat(fn, delay) {
  async function tick() {
    try { if (!document.hidden) await fn(); }
    finally { setTimeout(tick, delay); }
  }
  tick();
}
function sensorBlock(s) {
  if (!s?.running || s.connection_lost) return "Waiting for a live runtime";
  if (s.output_source !== "SIMULATED" || !s.simulation?.sensors)
    return "Local inputs require SIMULATED sensors and GPIO";
  return "";
}
function demoBlock(s) {
  return sensorBlock(s) || (s.remote_level ? "Wait for the active remote alert to clear" : "");
}
function setChip(id, label, link) {
  const local = link?.connected;
  put(id, label + (local ? "" : " offline"));
  if (local) byId(id).append(el("small",linkStatus(link, id === "chip-mesh" ? "mesh" : "zigbee")));
  byId(id).classList.toggle("online", !!local);
  byId(id).title = "Local status only · Check Radio Lab for RF evidence";
}
function publish(s) {
  const live = s.running;
  const badge = byId("badge-sim");
  if (!s.simulation && !lastGood) { badge.hidden = false; badge.textContent = "UNKNOWN"; }
  if (s.simulation && (s.running || badge.hidden)) {
    badge.hidden = false;
    badge.textContent = s.mesh?.expected && s.simulation.sensors ? "HYBRID" : !s.simulation.any ? "HARDWARE" :
      (s.simulation.sensors && s.mesh.simulated && s.zigbee.simulated ? "SIMULATED" : "MIXED · SIMULATED");
  }
  put("heartbeat", s.connection_lost ? "Offline" : !live ? "Stopped" :
    reconnectedTimer ? "Reconnected" : "Running");
  byId("heartbeat").classList.toggle("online", !!live);
  setChip("chip-mesh", "LoRa", live && s.mesh);
  setChip("chip-zigbee", "Zigbee", live && s.zigbee);
  if (byId("stop-all")) byId("stop-all").disabled = !live || s.output_source === "DISABLED";
  stateListeners.forEach(fn => fn(s));
}
function offline() {
  clearTimeout(reconnectedTimer);
  reconnectedTimer = null;
  connectionLost = true;
  setStaleClass(true);
  setBanner("offline", "CONNECTION LOST · Readings unavailable");
  publish({connection_lost:true});
}

function ensureBanner() {
  if (!bannerEl) {
    bannerEl = document.getElementById("state-banner");
    if (!bannerEl) {
      bannerEl = el("div", "", "state-banner");
      bannerEl.id = "state-banner";
      bannerEl.setAttribute("role", "status");
      bannerEl.setAttribute("aria-live", "polite");
      document.querySelector(".topbar").after(bannerEl);
    }
  }
  return bannerEl;
}

function setBanner(state, message) {
  const banner = ensureBanner();
  banner.textContent = message || state;
  banner.className = "state-banner state-" + state;
  banner.hidden = false;
}

function hideBanner() {
  if (bannerEl) bannerEl.hidden = true;
}

function setStaleClass(stale) {
  document.body.classList.toggle("stale", stale);
}

function schedulePoll(delayMs) {
  clearTimeout(pollTimer);
  pollTimer = setTimeout(poll, delayMs);
}

async function poll() {
  if (pollInFlight) { schedulePoll(POLL_MS); return; }
  if (document.hidden) { schedulePoll(POLL_MS); return; }

  pollInFlight = true;
  const result = await api("/api/state/?instruments=1");
  pollInFlight = false;

  if (result.ok && typeof result.data?.running === "boolean" && result.data.simulation && result.data.mesh && result.data.zigbee) {
    const s = result.data;
    if (!s.sensor_status) s.sensor_status = "NO_DATA";
    const wasDisconnected = connectionLost;
    lastGood = s;
    lastOkMs = Date.now();
    connectionLost = false;
    consecutiveFailures = 0;

    clearTimeout(staleTimer);
    staleTimer = setTimeout(offline, STALE_AFTER_MS);
    setStaleClass(false);
    if (!s.running) {
      clearTimeout(reconnectedTimer);
      reconnectedTimer = null;
      setBanner("stopped", "RUNTIME STOPPED");
    } else if (wasDisconnected) {
      onReconnected();
    } else if (!reconnectedTimer) hideBanner();
    schedulePoll(POLL_MS);
    publish(s);
  } else {
    consecutiveFailures++;
    if (!lastOkMs || Date.now() - lastOkMs >= STALE_AFTER_MS) offline();
    const backoff = Math.min(POLL_MS * Math.pow(2, consecutiveFailures), BACKOFF_MAX_MS);
    schedulePoll(backoff);
  }
}

function onReconnected() {
  if (reconnectedTimer) clearTimeout(reconnectedTimer);
  setBanner("live", "Reconnected");
  reconnectedTimer = setTimeout(function () {
    hideBanner();
    reconnectedTimer = null;
  }, 3000);
}

const modeNames = { simulation: "sim", hardware: "hw", "1": "sim", "0": "hw" };
function setModePill(mode) {
  mode = modeNames[mode] || mode;
  if (!mode) return;
  document.querySelectorAll(".mode-pill button").forEach(function (b) {
    const selected = (modeNames[b.dataset.mode] || b.dataset.mode) === mode;
    b.classList.toggle("active", selected);
    b.setAttribute("aria-pressed", selected);
  });
}

/* Mode switch: confirm first, then POST /api/mode/ and show the per-subsystem result. */
function confirmDialog(title, text, onYes) {
  const dialog = document.getElementById("confirm-dialog");
  document.getElementById("confirm-title").textContent = title;
  document.getElementById("confirm-text").textContent = text;
  document.getElementById("confirm-progress").textContent = "";
  dialog.hidden = false;
  byId("confirm-no").focus();
  document.getElementById("confirm-yes").onclick = async function () {
    dialog.hidden = true;
    await onYes();
  };
  document.getElementById("confirm-no").onclick = function () { dialog.hidden = true; };
}

async function switchMode(mode) {
  mode = modeNames[mode] || mode;
  confirmDialog("Switch mode", "Outputs will be switched off, the runtime restarts and takes a few seconds. " +
    "Confirm to switch to " + mode + ".", async function () {
    const result = await api("/api/mode/", "POST", { mode: mode, confirm: true });
    if (!result.ok) { toast(result.data.error || "Profile change unconfirmed. Check Settings.", true); return; }
    setModePill(result.data.mode);
    const subs = result.data.subsystems || {};
    const lines = Object.keys(subs).map(function (k) {
      return k + ": " + subs[k].state + (subs[k].reason ? " (" + subs[k].reason + ")" : "");
    });
    toast("Mode " + result.data.mode + " — " + lines.join("; "));
    document.getElementById("confirm-progress").textContent = lines.join("; ");
  });
}

document.querySelectorAll(".mode-pill button").forEach(function (b) {
  b.addEventListener("click", function () { switchMode(b.dataset.mode); });
});

document.querySelectorAll("[data-nav]").forEach(function (a) {
  if (a.dataset.nav === document.body.dataset.page) { a.classList.add("active"); }
});

byId("stop-all")?.addEventListener("click", function () {
  confirmDialog("Outputs off", "Switches the buzzer and the LED off now. A real alert will switch them on again.", async function () {
    const result = await api("/api/outputs/off/", "POST", {});
    toast(result.ok ? "Test outputs off. A real alert will switch them on again." : (result.data.error || "refused"), !result.ok);
  });
});

document.addEventListener("DOMContentLoaded", poll);

function renderPins(pins) {
  const body = byId("pins");
  body.replaceChildren();
  for (const row of pins.rows) {
    if (row.bcm == null) continue;
    const tr = el("tr");
    const level = row.enabled ? pins.levels?.[row.signal_name] : "Disabled";
    for (const value of [row.signal_name, row.bcm, row.header, level]) tr.append(el("td", value ?? "—"));
    body.append(tr);
  }
}
function outcome(row) {
  return row?.outcome || ({SKIP:"SKIPPED",REFUSED:"BLOCKED"})[row?.status] || row?.status || "NOT RUN";
}
document.body.classList.toggle("compact",localStorage.avsCompact==="1");
byId("density")?.addEventListener("click",()=>localStorage.avsCompact=+document.body.classList.toggle("compact"));
