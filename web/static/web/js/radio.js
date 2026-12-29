"use strict";
/* Radio tab: live packets table (GET /api/packets/), filters, detail sheet, send test.
   Columns come from the keys the rows really have, so nothing is invented here. */

const REFRESH_MS = 2000;
let paused = false;
let timer = null;

function filterParams() {
  const params = new URLSearchParams({ limit: "60" });
  const pick = function (id, key) {
    const value = document.getElementById(id).value;
    if (value) params.set(key, value);
  };
  pick("filter-radio", "radio");
  pick("filter-direction", "direction");
  pick("filter-result", "result");
  const within = document.getElementById("filter-within").value;
  if (within) params.set("within", within);
  return params;
}

async function loadPackets() {
  if (paused || document.hidden) return;
  const query = filterParams().toString();
  const result = await api("/api/packets/?" + query);
  if (paused || query !== filterParams().toString()) return;
  if (!result.ok) { toast(result.data.error || "packets query failed", true); return; }
  const rows = result.data.rows || [];
  const text = document.getElementById("filter-text").value.trim().toLowerCase();
  const shown = text ? rows.filter(function (r) {
    return JSON.stringify(r).toLowerCase().indexOf(text) >= 0;
  }) : rows;
  paintTable(shown);
}

function paintTable(rows) {
  const body = document.getElementById("packets");
  const keys = ["time","id","radio","direction","result","source","dest","provenance"];
  const head = document.querySelector("#messages-card thead tr");
  head.innerHTML = "";
  keys.forEach(function (key) { head.appendChild(el("th", key)); });
  body.innerHTML = "";
  if (!rows.length) {
    const cell = el("td","No matching packet records.");
    cell.colSpan = keys.length;
    body.insertRow().append(cell);
  }
  rows.slice(0, 200).forEach(function (row) {
    const tr = el("tr", "", "row-click");
    keys.forEach(function (key) {
      const value = key === "time" ? clockTime(row.time) : row[key];
      tr.appendChild(el("td", value === undefined || value === null ? "" : String(value),
        typeof value === "number" ? "num" : ""));
    });
    tr.tabIndex = 0;
    tr.onkeydown = e => { if (e.key === "Enter") openDetail(row); };
    tr.addEventListener("click", function () { openDetail(row); });
    body.appendChild(tr);
  });
}

function openDetail(row) {
  const sheet = document.getElementById("packet-detail");
  document.getElementById("packet-detail-body").textContent = JSON.stringify(row, null, 2);
  sheet.hidden = false;
}

document.getElementById("packet-close").addEventListener("click", function () {
  document.getElementById("packet-detail").hidden = true;
});

document.getElementById("pause").addEventListener("click", function () {
  document.getElementById("resume").disabled = false;
  paused = true;
  clearInterval(timer);
  timer = null;
});

document.getElementById("resume").addEventListener("click", function () {
  document.getElementById("resume").disabled = true;
  paused = false;
  loadPackets();
  start();
});

document.getElementById("mesh-test").addEventListener("click", async function () {
  const text = document.getElementById("test-text").value;
  const result = await api("/api/mesh/test/", "POST", { text: text, confirm: true });
  document.getElementById("send-result").textContent = result.ok
    ? "SIMULATED · " + result.data.sent_bytes + " bytes sent locally"
    : "refused: " + (result.data.error || result.status);
  loadPackets();
});

function start() {
  if (timer) clearInterval(timer);
  timer = setInterval(loadPackets, REFRESH_MS);
}

["filter-radio", "filter-direction", "filter-result", "filter-within", "filter-text"].forEach(function (id) {
  document.getElementById(id).addEventListener("change", loadPackets);
});

loadPackets();
start();

onState(s => {
  const ready = s.running && s.mesh.simulated && s.mesh.connected;
  byId("mesh-test").disabled = !ready;
  byId("loop").disabled = !ready;
  const reason = "Requires a running SIMULATED mesh link.";
  if (!ready) put("send-result",reason);
  else if (byId("send-result").textContent === reason) put("send-result","");
});
byId("loop").onclick = async () => {
  const r = await api("/api/tests/run/","POST",{name:"mesh_loopback"});
  put("reply", r.ok ? r.data.results[0].detail : r.data.error || "Request failed");
};
const showMetric = (v,unit) => v == null ? "—" : v + " " + unit;
function panel(title, model, records) {
  const card = el("article",undefined,"card");
  card.append(el("h2", title));
  const id = model === "SEEED_XIAO_S3" ? "!62f9fd48" : "!43591484";
  const link = records.find(l => !l.simulated && (l.device?.node === id || l.expected === id));
  const t = link?.traffic || {};
  const d = link?.device || {};
  if (!link) card.append(el("p","Offline · No live board metadata."));
  const details = el("dl");
  const fields = {
    "Name / ID":d.node || link?.expected,
    "USB path":link?.port, "Board":d.model, "Firmware":d.firmware,
    "Region / preset":[d.region,d.preset].filter(Boolean).join(" / "),
    "Serial owner":link ? (link.owned ? "AVS" : "Unowned by AVS") : null,
    "USB":link?.transport === "serial" && link.usb_present && link.owned ? "USB CONNECTED" : "Unverified",
    "Protocol": link?.connected ? "PROTOCOL READY" : link?.retrying ? "Reconnecting" : link?.state === "connecting" ? "Connecting" : linkStatus(link,"mesh"),
    "Source":link ? "Physical USB" : null, "Last connected":t.last_connection,
    "Reconnects":t.reconnects, "TX / RX":link ? t.sent + " / " + t.received : null,
    "Last TX":t.last_tx, "Last peer RX":t.last_rx, "Routing ACK":t.ack,
    "RSSI / SNR":showMetric(t.rssi,"dBm") + " / " + showMetric(t.snr,"dB"),
    "Undecoded encrypted":t.encrypted, "Delivery verified":t.last_verified,
    "Role":d.device_role, "Rebroadcast":d.rebroadcast, "Power":showMetric(d.tx_dbm,"dBm"),
    "TX enabled":d.tx_enabled == null ? null : d.tx_enabled ? "Yes" : "No", "Error":link?.error
  };
  for (const [label,value] of Object.entries(fields)) details.append(el("dt",label),el("dd",String(value ?? "—")));
  if (link) {
    card.append(el("b", fields.Protocol+" · "+id), el("p",[d.firmware,fields["Region / preset"],d.channels?.[0]?.name].filter(Boolean).join(" · ")),
      el("p","TX / RX "+fields["TX / RX"]+" · Reconnects "+t.reconnects+" · Last verified "+(t.last_verified || "—")));
  }
  {
    const more = el("details");
    more.append(el("summary",link ? "Serial and protocol details" : "Session fields · unavailable"),details);
    card.append(more);
  }
  return card;
}
repeat(async () => {
  const r = await api("/api/devices/");
  const links = r.ok ? [r.data.radios.meshtastic, ...(r.data.radios.xiao ? [r.data.radios.xiao] : []), ...r.data.devices.filter(d => d.link).map(d => ({
    ...d.link, port: d.by_id || d.link.port || d.address
  }))] : [];
  const expanded = [...byId("nodes").children].map(card => card.querySelector("details")?.open);
  byId("nodes").replaceChildren(panel("Node A · Seeed XIAO S3","SEEED_XIAO_S3",links),
    panel("Node B · Heltec Wireless Paper","HELTEC_WIRELESS_PAPER",links));
  Array.from(byId("nodes").children).forEach((card,i) => {
    const more = card.querySelector("details");
    if (more && expanded[i]) more.open = true;
  });
  const tests = await api("/api/tests/");
  const row = tests.data.results?.find(test => test.name === "mesh_loopback");
  if (row) {
    const description = row.detail.startsWith(outcome(row)) ? row.detail : outcome(row) + " · " + row.detail;
    put("reply",description + (row.data?.message_id != null ? " · ID " + row.data.message_id : ""));
  }
},2500);
