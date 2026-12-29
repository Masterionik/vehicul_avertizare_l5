"use strict";
/* Logs tab: live viewer over GET /api/logs/, filters, pause, copy and downloads. */

const REFRESH_MS = 2500;
let paused = false;
let timer = null;


function logParams() {
  const params = new URLSearchParams({ limit: "100" });
  const level = document.getElementById("filter-level").value;
  const logger = document.getElementById("filter-logger").value.trim();
  const text = document.getElementById("filter-text").value.trim();
  if (level) params.set("level", level);
  if (logger) params.set("logger", logger);
  if (text) params.set("q", text);
  return params;
}

async function loadLog() {
  if (paused || document.hidden) return;
  const query = logParams().toString();
  const result = await api("/api/logs/?" + query);
  if (paused || query !== logParams().toString()) return;
  if (!result.ok) { toast(result.data.error || "log query failed", true); return; }
  const rows = result.data.rows || [];
  const list = document.getElementById("log-lines");
  list.replaceChildren();
  if (!rows.length) {
    list.insertRow().insertCell().colSpan = 5;
    list.rows[0].cells[0].textContent = "No matching events.";
  }
  for (const row of rows) {
    const tr = list.insertRow();
    const source = row.provenance || row.source || (row.message.includes("SIMULATED") ? "SIMULATED" : "Unspecified");
    for (const field of [clockTime(row.time),row.level,row.logger,source,row.message]) tr.insertCell().textContent = field;
    if (row.level === "ERROR") tr.className = "fail";
  }
}

document.getElementById("pause").addEventListener("click", function () {
  document.getElementById("resume").disabled = false;
  paused = true;
  clearInterval(timer);
  timer = null;
});

document.getElementById("resume").addEventListener("click", function () {
  document.getElementById("resume").disabled = true;
  paused = false;
  loadLog();
  start();
});

document.getElementById("copy-visible").addEventListener("click", function () {
  const text = Array.from(document.querySelectorAll("#log-lines tr")).map(function (li) { return li.innerText; }).join("\n");
  if (navigator.clipboard) { navigator.clipboard.writeText(text).then(function () { toast("Copied " + text.split("\n").length + " lines"); }).catch(() => toast("Clipboard unavailable", true)); }
  else { toast("Clipboard not available in this browser", true); }
});

["filter-level", "filter-logger", "filter-text"].forEach(function (id) {
  document.getElementById(id).addEventListener("change", function () {

    document.getElementById("log-lines").innerHTML = "";
    loadLog();
  });
});

loadLog();
start();

function start() {
  if (timer) clearInterval(timer);
  timer = setInterval(loadLog, REFRESH_MS);
}
repeat(async()=>{
  const [s,r]=await Promise.all([api("/api/system/"),api("/api/radio-lab/")]);
  const d=s.data;
  put("health",s.ok && r.ok?"API online · "+d.steps+" steps · Max "+d.step_time.max_ms+" ms · "+d.step_time.slow_steps+" slow · Sensor "+(lastGood?.sample_age_ms??"—")+" ms · "+r.data.compatibility+" · "+Object.entries(r.data.nodes).map(([k,n])=>k+" owned · "+n.traffic.reconnects+" reconnects").join(" / ")+" · Django "+d.versions.django+" · "+(d.versions.revision||"Revision unavailable"):"API unavailable");
},4000);
