"use strict";
onState(s => {
  const enabled = s.running && s.output_source !== "DISABLED";
  put("source", s.running ? s.output_source : null);
  put("reading", (rangeCm(s) ?? "—") + " cm");
  put("age", s.running ? s.sensor_status + " · Sample age " + (s.sample_age_ms ?? "—") + " ms" : "Unavailable");
  put("edges", enabled ? s.vibration_edges_total + " edges" : null);
  put("threshold", enabled ? "Impact " + (s.impact ? "active" : "idle") + " · " +
      s.impact_min_edges + " edges in 300 ms" : "Input unavailable");
  put("pattern", enabled ? s.alert_pattern + " · Green LED " + (s.green_led ? "on" : "off") + " · Red LED " + (s.led ? "on" : "off") +
    " · Buzzer " + (s.buzzer ? "on" : "off") : null);
  byId("read").disabled = !enabled;
});
byId("read").onclick = async () => {
  const r = await api("/api/distance/read/", "POST", {});
  put("read-result", r.ok ? "Last request · " + (r.data.valid ? r.data.distance_cm + " cm" : "No data") :
      r.data.error || "Read failed");
};
document.querySelectorAll("[data-output]").forEach(b => b.onclick = async () => {
  if (!byId("pulse-ms").reportValidity()) return;
  const ms = byId("pulse-ms").valueAsNumber;
  const r = await api("/api/pulse/" + b.dataset.output + "/", "POST", {duration_ms:ms});
  put("bench-result", r.ok ? b.textContent + " requested · " + ms + " ms" : r.data.error || "Pulse refused");
});

repeat(async () => {
  const result = await api("/api/system/");
  if (result.ok) renderPins(result.data.pins);
}, 5000);
