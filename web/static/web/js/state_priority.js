"use strict";
/* State priority (Prompt 3, testable): the highest-priority state wins the banner.
   Pure function, no DOM. Exported for node tests and used by dashboard.js. */

const STATE_PRIORITY = ["CONNECTION LOST", "SENSOR FAULT", "IMPACT", "DANGER", "WARNING", "CAUTION", "NO TARGET", "CLEAR"];

function linkStatus(link, radio) {
  if (!link?.connected) return "OFFLINE";
  if (link.simulated) return "SIMULATED LINK";
  if (radio === "mesh") return "PROTOCOL READY";
  return link.owned && link.usb_present && ["serial","zigbee"].includes(link.transport)
    ? "USB CONNECTED" : "SERIAL OPEN";
}

function rangeCm(s) {
  if (!s?.running || s.output_source === "DISABLED" || s.connection_lost || s.sensor_fault || s.no_target ||
      (s.sensor_status && s.sensor_status !== "VALID") || s.sample_age_ms >= 500) return null;
  return Number.isFinite(s.distance_cm) && s.distance_cm >= 2 && s.distance_cm <= 400 ? s.distance_cm : null;
}

function resolveState(s) {
  if (!s || s.connection_lost) return "CONNECTION LOST";
  if (s.running === false) return "RUNTIME STOPPED";
  if (s.sensor_fault) return "SENSOR FAULT";
  if (s.impact) return "IMPACT";
  const level = Number(s.level || 0);
  if (level >= 3) return "DANGER";
  if (level === 2) return "WARNING";
  if (level === 1) return "CAUTION";
  if (s.no_target) return "NO TARGET";
  if (s.running && rangeCm(s) === null) return "NO DATA";
  if (s.sensor_status && s.sensor_status !== "VALID") return "NO DATA";
  if (s.distance_cm === null || s.distance_cm === 0 || (s.running && s.distance_cm === undefined)) return "NO DATA";
  return "CLEAR";
}

function remoteHazard(s) {
  const idle = {level:0, word:s.running && !s.connection_lost ? "No active alert" : "Unavailable", origin:"", detail:""};
  if (!s.running || s.connection_lost) return idle;
  const a = s.remote_level ? s.remote_alerts?.find(row => row.level === s.remote_level) || s.last_remote_alert : s.last_remote_alert;
  if (!a) return idle;
  const left = s.hold_ms?.[a.radio] / 1000 - a.age_s;
  const level = left > 0 && a.level === s.remote_level ? a.level : 0;
  const transport = a.receiver ? "LoRa RF VERIFIED" :
    (s.simulation?.[a.radio === "mesh" ? "meshtastic" : "zigbee"] ? "SIMULATED " : "") + a.radio;
  return {level, word:["No active alert","CAUTION","WARNING","DANGER"][level],
    origin:({"!62f9fd48":"Vehicle A","!43591484":"Vehicle B"}["!"+a.node?.toString(16)] || a.name || a.node) + " · " + (a.kind === 2 ? "Impact" : "Proximity"),
    detail:transport + " · HMAC valid · " + a.age_s + " s ago · " +
      (level ? left.toFixed(1) + " s left" : a.level ? "Expired" : "Cleared")};
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { remoteHazard, STATE_PRIORITY, resolveState, rangeCm, linkStatus };
}

function trialStats(rows, mode) {
  const tx = rows.filter(r=>r.provenance===mode && r.direction==="TX");
  const results = tx.map(t=>rows.find(r=>r.test_id===t.test_id && ["RX","RESULT"].includes(r.direction)));
  const latencies = results.filter(r=>r && ["RF VERIFIED","SIMULATED"].includes(r.outcome))
    .map(r=>r.latency_ms).sort((a,b)=>a-b);
  const n=latencies.length, mid=Math.floor(n/2);
  const failed=tx.filter(t=>t.outcome==="FAILED").length;
  const count=tx.length-failed;
  const median=n%2?latencies[mid]:(latencies[mid-1]+latencies[mid])/2;
  return count+" submitted · "+n+" verified · "+failed+" failed · "+
    results.filter(r=>r?.outcome==="TIMEOUT").length+" timed out · "+
    (count?(100*n/count).toFixed(1)+"% delivered":"—")+
    (n?" · min / median / max ms "+[latencies[0],median.toFixed(2),latencies[n-1]].join(" / "):"");
}
if (typeof module !== "undefined") module.exports.trialStats=trialStats;
