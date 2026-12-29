"use strict";
(() => {
  const field = name => document.getElementById("pair-" + name);
  const latest = field("latest");
  const source = field("source"), dest = field("dest"), kind = field("kind"), text = field("text");
  const columns = {timestamp:"UTC", direction:"Flow", route:"Route", kind:"Type",
    provenance:"Transport", ack:"Routing ACK", outcome:"Result", signature:"HMAC", latency_ms:"ms", details:"Message & metrics"};
  const address = field("address"), hybrid = byId("use-sample");
  let session, sample, rendered, approval, awaiting, sending = false;
  const observations=[...document.querySelectorAll(".observations input")];
  function review(){
    byId("open-rf").disabled=!!session || !observations.every(input=>input.validity.valid);
  }
  observations.forEach(input=>input.oninput=review);
  function guard() {
    const authorized = session ? session.ready : !hybrid.checked && approval?.source === source.value &&
      approval.kind === kind.value && approval.broadcast === (address.value === "Broadcast");
    const ready = !sending && authorized && (!hybrid.checked || sample?.kind === kind.value);
    const bytes=new TextEncoder().encode(text.value).length;
    field("rf-text").disabled = !ready || kind.value !== "TEXT" || !text.value.trim() || bytes>200;
    field("send").disabled = sending || (kind.value==="TEXT" && (!text.value.trim() || bytes>200));
    field("rf-clear").disabled = !ready || kind.value === "TEXT";
  }
  const show = v => v == null ? "—" : typeof v === "object" ? JSON.stringify(v) : String(v);
  const summary = r => [r.timestamp, r.provenance, r.source + " → " + r.dest, r.kind,
    show(r.payload), r.signature && "HMAC " + r.signature, r.outcome].filter(Boolean).join(" · ");

  function render(data) {
    if (latest) {
      const row = data.history.find(r => r.direction === "RX");
      latest.textContent = row ? summary(row) : "No pair reception recorded";
      return;
    }
    session = data.session;
    review();
    put("session-state", session ? session.remaining+" remaining · "+session.seconds+" s · "+(session.ready?"Ready":"Waiting") : "Session closed");
    put("audit", data.audit.map(a=>clockTime(a.time)+" "+a.action).join(" · "));
    approval = data.approval;
    guard();
    put("pair-reason",session ? (session.ready?"Check selected kind, sample and text length.":"Waiting for peer callback.") :
      approval?"Match released sender, type and address.":data.block);
    field("status").textContent = session ? "Supervised" : approval ? "APPROVED · " + approval.source + " · " + approval.kind + (address.value==="Broadcast" ? " · CHANNEL BROADCAST" : " · DIRECT") : "RF BLOCKED";
    const result = awaiting && data.history.find(r => r.test_id === awaiting && ["RX","RESULT"].includes(r.direction));
    if (result) {
      field("result").textContent = summary(result);
      awaiting = null;
    }
    field("block").textContent = (session ? "Confirm each send." : data.block) + " Reported configuration: " + data.compatibility;
    field("nodes").replaceChildren(...Object.entries(data.ids).map(([label, id]) => {
      const n = data.nodes[label];
      const status = n ? ["USB CONNECTED", "PROTOCOL READY", n.region, n.preset,
        "slot " + (n.slot === 0 ? "auto" : show(n.slot)), n.channels.map(c => c.role + " " + (c.name || "(default)")).join(", ")].join(" · ")
        : "No verified USB session";
      return el("p", label + " " + id + " · " + status);
    }));
    const fingerprint = JSON.stringify(data.history);
    if (rendered === fingerprint) return;
    rendered = fingerprint;
    byId("statistics").replaceChildren(...["USB","SIMULATED"].map(mode=>el("p",
      (mode==="USB"?"LoRa RF · USB host":mode)+" · "+trialStats(data.history,mode))));
    field("rows").replaceChildren(...data.history.map(row => {
      const tr = el("tr");
      const values = {...row, provenance:row.provenance==="USB"?"LoRa RF / USB":row.provenance, timestamp:row.timestamp.slice(11, 23), route:row.source + (row.broadcast ? " ⇢ Channel ⇢ " : " → ") + row.dest};
      const more = el("details");
      const level = row.payload?.level;
      const title = level == null ? "Inspect" : (level === 0 ? "CLEAR" : "Level " + level);
      more.append(el("summary", typeof row.payload === "string" ? row.payload : title),
        el("p", row.wrapped ? "AVS1 · Signed frame over text" : row.kind),
        el("p", (row.hybrid?"SIMULATED proximity · ":"")+show(row.payload)), el("p", row.timestamp),
        el("p", "Packet ID " + show(row.packet_id) + " · Test ID " + show(row.test_id)),
        el("p", "RSSI " + show(row.rssi) + " dBm · SNR " + show(row.snr) + " dB"));
      for (const key of Object.keys(columns)) {
        const cell = el("td");
        cell.append(key === "details" ? more : show(values[key]));
        tr.append(cell);
      }
      return tr;
    }));
    if (!data.history.length) {
      const cell = el("td","No pair traffic recorded");
      cell.colSpan = Object.keys(columns).length;
      field("rows").insertRow().append(cell);
    }
  }

  let pending = false;
  async function refresh() {
    if (pending || document.hidden) return;
    pending = true;
    const r = await api("/api/radio-lab/");
    pending = false;
    if (r.ok) render(r.data);
    else {
      approval = session = null;
      if (!latest) put("session-state","Unknown · offline");
      if (!latest) guard();
      (latest || field("nodes")).textContent = "Pair monitor offline · status unavailable";
    }
  }

  if (!latest) {
    Object.values(columns).forEach(title => field("head").append(el("th", title)));
    function preview() {
      guard();
      text.hidden = kind.value !== "TEXT";
      field("preview").textContent = "Route · " + source.value + " → " + dest.value + " · " +
        (text.hidden ? "Signed " + kind.value + " · Physical alerts reach Driver Mode after verified reception" : new TextEncoder().encode(text.value).length+" / 200 bytes");
    }
    const other = v => v === "A" ? "B" : "A";
    source.onchange = () => { dest.value = other(source.value); preview(); };
    dest.onchange = () => { source.value = other(dest.value); preview(); };
    field("swap").onclick = () => { source.value = dest.value; source.onchange(); };
    kind.onchange = hybrid.onchange = address.onchange = text.oninput = preview;
    onState(s=>{
      const enabled = s.running && s.output_source==="SIMULATED" && s.mesh.expected && !s.mesh.simulated;
      byId("sample-set").disabled = !enabled;
      sample = enabled && rangeCm(s)!=null && !s.impact ? {cm:s.distance_cm,kind:["CLEAR","CAUTION","WARNING","DANGER"][s.level]} : null;
      put("sample-status",sample ? "SIMULATED "+sample.cm+" cm · Select "+sample.kind : "Requires a valid hybrid reading");
      guard();
    });
    byId("sample-set").onclick=async()=>{
      const r=await api("/api/sim/distance/","POST",{distance_cm:byId("sample-cm").value});
      toast(r.ok?"SIMULATED input applied locally":r.data.error,!r.ok);
    };
    async function control(action){
      const values=id=>({A:Number(byId(id+"-A").value),B:Number(byId(id+"-B").value)});
      if(action==="open" && !confirm("I verified antennas, board bands, permission, ERP, channel, frequency, power and airtime for both radios. Open one supervised session?")) return;
      const r=await api("/api/radio-lab/","POST",{action,confirmed:true,observed_hz:values("hz"),tx_dbm:values("db")});
      if(r.ok){
        observations.forEach(input=>input.value="");
        review();
      }
      toast(r.ok?"Session updated":r.data.error || "Check session state",!r.ok);
      refresh();
    }
    byId("open-rf").onclick=()=>control("open");
    byId("cancel-rf").onclick=()=>control("cancel");
    preview();
    async function send(mode) {
      if (mode === "RF" && !confirm("Submit one physical " + kind.value + " from " + source.value + (address.value==="Broadcast" ? " on AVS_TEST broadcast, observing " : " to ") + dest.value + (hybrid.checked?" with SIMULATED "+sample.cm+" cm":"")+"?")) return;
      sending = true;
      guard();
      field("send").disabled = true;
      field("result").textContent = mode + " · Pending…";
      const r = await api("/api/radio-lab/", "POST", {source:source.value, dest:dest.value,
        mode, kind:kind.value, text:text.value, broadcast:address.value==="Broadcast",
        ...(mode==="RF" && session ? {ticket:session.ticket,confirm:true,hybrid:hybrid.checked,cm:sample?.cm} : {})});
      field("result").textContent = r.ok ? summary(r.data) : r.data.error || r.data.outcome || "Request failed";
      if (mode === "RF") {
        approval = session = null;
        awaiting = r.data.test_id;
        if (!r.status) field("result").textContent = "Outcome unknown · Check history before any further action";
      }
      sending = false;
      guard();
      refresh();
    }
    field("send").onclick = () => send("SIMULATED");
    field("rf-text").onclick = field("rf-clear").onclick = () => send("RF");
  }
  refresh();
  setInterval(refresh, 2000);
})();
