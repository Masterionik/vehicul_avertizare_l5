"use strict";

if (byId("banner")) {
  const obstacle=document.querySelector(".obstacle");
  const motion=matchMedia("(prefers-reduced-motion: reduce)");
  const fullRange=400, travel=125;
  onState(s => {
    const word = resolveState(s);
    const cm = rangeCm(s);
    byId("banner").dataset.state = word;
    byId("banner").dataset.level = cm === null ? "" : s.level;
    put("banner-word", word==="NO TARGET"?"NO DATA":word);
    const distance=byId("distance");
    if(cm!==null && distance.textContent!==String(cm) && !motion.matches){
      distance.animate([{transform:"translateY(3px)"},{transform:"translateY(0)"}],150);
    }
    put("distance", cm);
    obstacle.style.transform=cm===null?"":`translateY(${travel*(1-cm/fullRange)}px)`;
    const hybrid = s.simulation?.sensors && s.mesh?.expected;
    const hazard = remoteHazard(s);
    byId("hazard").dataset.severity = hazard.level;
    put("hazard-level", hazard.word);
    put("origin", hazard.origin);
    put("reception", hazard.detail);
    put("link-health", !s.running ? "Links unavailable" : s.mesh?.simulated ? "SIMULATED links" :
      s.mesh?.connected && s.xiao_connected ? "LoRa · Both ready" :
      s.mesh?.connected || s.xiao_connected ? "LoRa · Degraded" : "LoRa · Disconnected");
    const remoteSim = s.simulation?.meshtastic && s.simulation?.zigbee;
    put("sensor", !s.running ? "Sensor unavailable" : s.output_source === "DISABLED" ?
      "Local sensor disabled" : "Local · " +
      (s.sensor_status === "NO_TARGET" ? "NO DATA · No echo" : (s.sensor_status || "NO DATA").replaceAll("_"," ")) +
      " · " + s.output_source + (s.sample_age_ms == null ? "" : " · " + s.sample_age_ms + " ms") + (hybrid ? " · HYBRID" : "") + (s.impact && s.level ? " · Level " + s.level : ""));
    for (const id of ["impact","green_led","led","buzzer","remote"]) {
      const active = s.running && (id === "remote" ? s.remote_level : s[id]);
      put(id, !s.running ? "—" : id === "remote" ? (active ? "L" + active + (remoteSim ? " · SIMULATED" : s.last_remote_alert?.receiver ? " · LoRa" : "") : "Remote idle") :
          active ? "On" : "Off");
      byId(id).classList.toggle("lit", !!active);
    }
  });
} else {
  async function demoStatus() {
    const result = await api("/api/sim/demo/status/");
    if (!result.ok) { put("demo-state","Unavailable"); return; }
    byId("demo-start").disabled = result.data.running || connectionLost || !!demoBlock(lastGood);
    byId("demo-stop").disabled = !result.data.running;
    const box = document.getElementById("demo-steps");
    box.innerHTML = "";
    document.getElementById("demo-state").textContent = result.data.running ? "running" : "idle";
    (result.data.steps || []).forEach(function (step) {
      box.appendChild(el("li", step.step + "  " + clockTime(step.time) + "  " + step.result + " · " + step.detail, "mono"));
    });
    document.getElementById("demo-summary").textContent = result.data.summary || "";
  }

  document.getElementById("demo-start").addEventListener("click", async function () {
    byId("demo-start").disabled = true;
    const result = await api("/api/sim/demo/start/", "POST", {});
    toast(result.status === 202 ? "SIMULATED demo started" : (result.data.error || result.data.result?.detail || "refused"), !result.ok);
    demoStatus();
  });

  document.getElementById("demo-stop").addEventListener("click", async function () {
    const result = await api("/api/sim/demo/stop/", "POST", {});
    toast(result.ok ? "Demo stopped" : (result.data.error || "refused"), !result.ok);
    demoStatus();
  });

  repeat(demoStatus, 2000);
}
