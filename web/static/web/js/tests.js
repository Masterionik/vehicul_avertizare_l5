"use strict";
const groups = {
  "L4 · MCD": ["ultrasonic","vibration","buzzer_led","led_pulse","buzzer_pulse"],
  "L5 · RTE": ["rte"],
  "L6 · Application": ["demo"],
  Integration: ["ultrasonic_burst","vibration_watch","buzzer_vibration"],
  Radio: ["meshtastic","zigbee","mesh_loopback","zigbee_loopback"]
};
const results = new Map();
const pending = new Set();
const queued = new Map();
const JOB_TIMEOUT_MS = 30000;
let revision = 0;
let snapshot;
function blocked(name) {
  const s = snapshot;
  if (!s?.running) return "Runtime unavailable";
  if (name === "demo") return demoBlock(s);
  const link = name.startsWith("mesh") ? s.mesh : name.startsWith("zigbee") ? s.zigbee : null;
  if (link) return link.simulated && link.connected ? "" : "Requires a connected SIMULATED link";
  if (name === "rte") return "";
  if (s.output_source === "DISABLED") return "GPIO disabled";
  if (s.output_source === "SIMULATED" && ["led_pulse","buzzer_pulse",...groups.Integration].includes(name))
    return "Hardware jobs require real GPIO";
  if (s.level || s.impact || s.remote_level) {
    if (/buzzer|led|all/.test(name)) return "Alert owns outputs";
  }
  return "";
}
function updateButtons() {
  const reasons = new Set();
  document.querySelectorAll("[data-test],[data-output]").forEach(b => {
    const name = b.dataset.test || b.dataset.output;
    const reason = blocked(name);
    b.title = reason;
    const hint = b.closest(".check-row")?.querySelector("span");
    if (hint && !results.has(name)) hint.textContent = reason;
    b.disabled = !!reason || pending.size > 0 || outcome(results.get(name)) === "RUNNING";
    if (reason) reasons.add(reason);
  });
  put("gate", pending.size ? "Submitting…" : [...reasons].join(" · "));
}
onState(s => { snapshot = s; updateButtons(); });
async function runCheck(name) {
  if (pending.size || blocked(name)) return;
  revision++;
  pending.add(name);
  updateButtons();
  const r = await api("/api/tests/run/", "POST", {name});
  pending.delete(name);
  if (!r.ok) toast(r.data.error || "Test request failed", true);
  if (r.status === 202) queued.set(name, {row:r.data.results[0], started:Date.now()});
  previousReport = null;
  paintResults(r.data.results || []);
  updateButtons();
}
function paintResults(rows) {
  const list = byId("test-rows");
  rows.forEach(row => results.set(row.name,row));
  list.replaceChildren();
  const validation = document.body.dataset.page === "tests";
  for (const [group,names] of Object.entries(groups)) {
    if (validation) list.append(el("h3",group));
    for (const name of names) {
      const row = results.get(name);
      if (!validation && !row) continue;
      const status = outcome(row);
      const item = el("div",undefined,"check-row");
      item.append(el("strong",name === "rte" ? "RTE" : name.replaceAll("_"," ")), el("b",status,
        status === "PASS" ? "pass" : status === "FAIL" ? "fail" : status === "SIMULATED" ? "badge" : "small"),
        el("span",row?.detail || blocked(name),"small"));
      if (validation) {
        const button = el("button","Run");
        button.dataset.test = name;
        button.setAttribute("aria-label","Run " + name);
        item.append(button);
      }
      list.append(item);
    }
  }
  if (!list.children.length) list.append(el("p","No results yet."));
}
document.addEventListener("click", event => {
  const button = event.target.closest("[data-test]");
  if (button) runCheck(button.dataset.test);
});
let previousReport;
repeat(async () => {
  if (pending.size) return;
  const before = revision;
  const r = await api("/api/tests/");
  if (!r.ok || before !== revision) return;
  const rows = r.data.results;
  // The result endpoint omits queued jobs until completion.
  for (const [name, job] of queued) {
    if (rows.some(row => row.name === name)) queued.delete(name);
    else if (Date.now() - job.started > JOB_TIMEOUT_MS || snapshot?.running === false) {
      queued.delete(name);
      toast("No final result received for " + name, true);
    } else rows.push(job.row);
  }
  const key = JSON.stringify(rows);
  if (previousReport !== key) {
    results.clear();
    paintResults(rows);
    previousReport = key;
    updateButtons();
  }
}, 1800);
