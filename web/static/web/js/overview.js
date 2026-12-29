"use strict";
onState(s => {
  put("summary",resolveState(s) + " · " + (rangeCm(s) ?? "—") + " cm");
  put("outputs",s.running ? s.sensor_status + " · " + s.output_source + " · " + s.alert_pattern +
    " · Green LED " + s.green_led + " / Red LED " + s.led + " / Buzzer " + s.buzzer + " commanded" : "Unavailable");
  put("links",s.running ? "LoRa · " + linkStatus(s.mesh,"mesh") + "\nZigbee · " + linkStatus(s.zigbee,"zigbee") : null);
  const alerts = byId("alerts");
  alerts.replaceChildren();
  for (const a of (s.remote_alerts || []).slice(0,3)) {
    alerts.append(el("p",[a.name,a.radio,s[a.radio]?.simulated ? "SIMULATED" : "", "Level " + a.level,a.age_s + " s ago"].join(" ")));
  }
  if (!alerts.children.length) alerts.append(el("p",s.running ? "No remote alerts recorded." : "Unavailable"));
});
repeat(async () => {
  const [system,tests,log] = await Promise.all(["system/","tests/","logs/?limit=3"].map(path => api("/api/"+path)));
  put("profile",lastGood?.mesh.expected && lastGood.simulation.sensors ? "HYBRID" : system.ok ? ({1:"SIMULATED",0:"Hardware",hw:"Hardware",sim:"SIMULATED",auto:"Auto"})[system.data.mode.mode] : null);
  const counts = {};
  for (const row of tests.data.results || []) counts[outcome(row)] = (counts[outcome(row)] || 0) + 1;
  put("checks",tests.ok ? Object.entries(counts).map(([k,v]) => v+" "+k).join(" · ") || "NOT RUN" : "Unavailable");
  const events = byId("events");
  events.replaceChildren();
  for (const row of log.data.rows || []) events.append(el("p",[clockTime(row.time),row.level,row.logger,row.message].join(" · ")));
  if (!events.children.length) events.append(el("p",log.ok ? "No events recorded." : "Unavailable"));
},4000);
repeat(async()=>{
  const r=await api("/api/network/");
  if(!r.ok)return;
  const {events,pair,vehicles}=r.data;
  put("population",Object.keys(pair.nodes).length+" USB ready · "+[vehicles.V2,vehicles.V3].filter(v=>v.available).length+" SIMULATED available · Uptime "+(lastGood?.uptime??"—")+" s");
  byId("activity").replaceChildren(el("p","Retained levels · "+[0,1,2,3].map(i=>"L"+i+" × "+events.filter(e=>e.level===String(i)).length).join(" / ")),
    ...events.slice(0,3).map(e=>el("p",clockTime(e.time)+" · "+e.vehicle+" · "+e.source+" "+e.detail)));
},3000);
