"use strict";
let studioState;
const transport = byId("transport");
const isPeerAlert = v => typeof v === "string" && v !== "impact";
function resetBody() {
  return studioState.mesh?.simulated && studioState.zigbee?.simulated ? {} : {scope:"local"};
}
function sceneBlock() {
  return sensorBlock(studioState) || (steps().some(isPeerAlert) && transport.disabled ?
    "Virtual alerts require a SIMULATED radio" : "");
}
function radioLabel(link) {
  if (link?.simulated) return "SIMULATED";
  if (link?.simulated !== false) return "unavailable";
  return link.connected ? "REAL · connected" : "REAL · offline";
}
onState(s => {
  studioState = s;
  const blocked = sensorBlock(s);
  byId("scenarios").disabled = !s.running;
  byId("scene").disabled = byId("vehicle").disabled = !!blocked;
  const pair = s.mesh?.expected && s.mesh.simulated === false ?
    "REAL · A " + (s.xiao_connected ? "connected" : "offline") +
    " · B " + (s.mesh.connected ? "connected" : "offline") : radioLabel(s.mesh);
  put("sources", !s.running ? blocked : "Sensors and GPIO · " + s.output_source +
    " | LoRa Meshtastic · " + pair + " | Zigbee · " + radioLabel(s.zigbee));
  for (const id of ["dist-slider","dist-value","dist-set","vib-count","vib-set","scenario-reset"])
    byId(id).disabled = !!blocked;
  document.querySelectorAll("[data-cm]").forEach(b => b.disabled = !!blocked);
  const routes = [...transport.options];
  for (const option of routes) option.disabled = s[option.value]?.simulated !== true;
  const route = routes.find(o => !o.disabled);
  if (route && s[transport.value]?.simulated !== true) transport.value = route.value;
  for (const id of ["transport","alert-level","peer-cm","alert-send"])
    byId(id).disabled = !!blocked || !route;
  put("peer-gate", blocked || (!route ? "Virtual alerts require a SIMULATED radio. Loss and recovery affect virtual vehicles only." :
    "Only SIMULATED transports can receive virtual alerts."));
  for (const option of byId("scene").options)
    option.disabled = !!blocked || (!route && scenes[option.value].some(isPeerAlert));
  byId("restart").disabled = !!blocked;
  for (const id of ["play","step","pause"]) byId(id).disabled = !!sceneBlock();
  if (sceneBlock()) pause();
  put("demo-gate", demoBlock(s));
  byId("demo-start").disabled = !!demoBlock(s) || byId("demo-state").textContent !== "idle";
  put("scenario", blocked || resolveState(s) + " · " + (rangeCm(s) ?? "—") +
    " cm · Impact threshold " + s.impact_min_edges + " edges · Remote L" + s.remote_level);
  put("actual", sceneBlock() || "Actual · "+resolveState(s)+" · "+(rangeCm(s)??"—")+" cm · Remote L"+s.remote_level);
});
async function inject(path, body, message) {
  const r = await api("/api/sim/" + path + "/", "POST", body);
  put("sim-result", r.ok ? message : r.data.error || "Request failed");
}
const slider = byId("dist-slider");
const number = byId("dist-value");
slider.oninput = () => number.value = slider.value;
number.oninput = () => slider.value = number.value;
function applyDistance(value) {
  if (value) number.value = slider.value = value;
  inject("distance", {distance_cm:value}, value ? value + " cm applied" : "No echo applied");
}
byId("dist-set").onclick = () => {
  if (number.value && number.reportValidity()) applyDistance(number.valueAsNumber);
};
document.querySelectorAll("[data-cm]").forEach(b => b.onclick = () => applyDistance(Number(b.dataset.cm)));
byId("vib-set").onclick = () => inject("vibration", {count:byId("vib-count").value}, "Edges injected");
byId("alert-send").onclick = () => inject("remote-alert", {
  vehicle:byId("vehicle").value, script:byId("alert-level").value, radio:byId("transport").value, cm:byId("peer-cm").valueAsNumber
}, "Alert queued locally");

const scenes={
  "Normal driving":[300],"Approach obstacle":[300,120,60,20],"Critical proximity":[20],
  "Collision":["impact"],"Remote hazard":["danger"],"Hazard cleared":["danger","clear"],
  "Radio loss":[false],"Radio recovery":[false,true],"Sensor unavailable":[0],
  "Multiple alerts":["warning","second"]
};
for(const name of Object.keys(scenes))byId("scene").add(new Option(name,name));
let cursor=0,timer,epoch=0,busy=false;
const steps=()=>scenes[byId("scene").value];
const peer=()=>byId("vehicle").value;
function pause(){
  clearTimeout(timer);
  epoch++;
}
async function reset(){
  pause();
  cursor=0;
  byId("progress").value=0;
  const r=await api("/api/sim/reset/","POST",resetBody());
  if(!r.ok)throw Error(r.data.error);
  slider.value=number.value=r.data.distance_cm;
  put("sim-result","SIMULATED scenario reset");
  put("expected","Ready · "+steps().length+" steps");
}
async function step(auto){
  if(cursor===steps().length){
    const before=epoch;
    await reset();
    if(epoch!==before+1)return;
  }
  const id=epoch, v=steps()[cursor], vehicle=peer();
  const distance=typeof v==="number", link=typeof v==="boolean", impact=v==="impact";
  const path=link?"network":distance?"sim/distance":impact?"sim/vibration":"sim/remote-alert";
  const body=link?{vehicle,available:v}:distance?{distance_cm:v}:impact?{count:6}:
    {radio:transport.value,vehicle:v==="second"?(vehicle==="V2"?"V3":"V2"):vehicle,script:v==="second"?"danger":v};
  const r=await api("/api/"+path+"/","POST",body);
  if(!r.ok)throw Error(r.data.error);
  byId("progress").max=steps().length;
  byId("progress").value=++cursor;
  put("expected","Expected · "+(link?vehicle+(v?" available":" offline"):distance?(v?v+" cm":"No echo"):impact?"Impact":body.vehicle+" "+body.script)+" · "+cursor+"/"+steps().length);
  if(auto && id===epoch && cursor<steps().length)timer=setTimeout(()=>run("next"),1800);
}
async function run(action){
  if(busy)return;
  busy=true;
  try{
    if(sensorBlock(studioState))throw Error(sensorBlock(studioState));
    if(action!=="restart" && sceneBlock())throw Error(sceneBlock());
    if(["restart","play"].includes(action)){
      const before=epoch;
      await reset();
      if(epoch!==before+1)return;
    }
    if(action!=="restart")await step(action!=="step");
  }catch(e){pause();toast(e.message,true);}
  finally{busy=false;}
}
for(const id of ["restart","play","step"])byId(id).onclick=()=>{pause();run(id);};
byId("pause").onclick=pause;
byId("scene").onchange=()=>{pause();cursor=0;byId("progress").value=0;};
byId("scenario-reset").onclick=()=>{pause();run("restart");};
repeat(async()=>{
  const r=await api("/api/network/");
  if(r.ok)byId("road").replaceChildren(...["Pi","V2","V3"].map(k=>{
    const v=r.data.vehicles[k], b=el("b",undefined,"badge");
    b.append(icon("dashboard")," "+k+" · "+(!v?"Local":!v.available?"Offline":v.last?v.last.kind+" "+v.last.distance_cm+" cm":"Available"));
    return b;
  }));
},1200);
