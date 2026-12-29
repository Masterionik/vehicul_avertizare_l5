"use strict";
(()=>{
  const motion=matchMedia("(prefers-reduced-motion: reduce)");
  const home=[44.435,26.1], zoom=13, markers=new Map();
  const map=L.map("map",{zoomAnimation:false,fadeAnimation:false,maxZoom:19}).setView(home,zoom);
  let data, selected="A", editing, tiles, timeout, previous;
  const grid="Demo positions only · Offline grid";
  function disconnect(){
    clearTimeout(timeout);
    if(tiles) tiles.remove().off();
    tiles=null;
  }
  function fit(){
    const points=Object.values(data?.vehicles||{}).map(v=>v.point).filter(Boolean);
    if(points.length) map.fitBounds(points,{maxZoom:14,padding:[42,42],animate:false});
    else map.setView(home,zoom,{animate:false});
  }
  function show(geo){
    byId("diagram").hidden=geo;
    byId("map").hidden=!geo;
    if(!geo || !tiles) put("map-info",geo?grid:"Architecture only · See Radio Lab for verified trials.");
    if(geo) map.invalidateSize({pan:false});
    if(matchMedia("(max-height: 540px)").matches){
      byId("scheme").closest(".card").scrollIntoView({block:"start"});
    }
  }
  byId("geo").onclick=()=>{disconnect();show(true);fit();};
  byId("scheme").onclick=()=>{disconnect();show(false);};
  byId("fit").onclick=()=>{show(true);fit();};
  byId("reset-view").onclick=()=>{show(true);map.setView(home,zoom,{animate:false});};

  // Bundled Leaflet lacks the referrerPolicy option. Send only the browser's
  // own origin for visible tiles, leaving Django's page policy intact.
  const OnlineTiles=L.TileLayer.extend({
    createTile(coords,done){
      const img=new Image();
      img.alt="";
      img.referrerPolicy="strict-origin";
      img.onload=()=>done(null,img);
      img.onerror=err=>done(err,img);
      img.src=this.getTileUrl(coords);
      return img;
    }
  });
  function fallback(){
    disconnect();
    put("map-info","Tiles unavailable · "+grid);
  }
  byId("tiles").onclick=()=>{
    if(tiles)return;
    const first=byId("map").hidden;
    show(true);
    if(first)fit();
    tiles=new OnlineTiles("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{
      updateWhenIdle:true,keepBuffer:0,
      attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
    }).on("loading",()=>{
      put("map-info","Loading OpenStreetMap…");
      clearTimeout(timeout);
      timeout=setTimeout(fallback,12000);
    }).on("tileerror",fallback).on("load",()=>{
      clearTimeout(timeout);
      put("map-info","OpenStreetMap · Demo positions only");
    });
    tiles.addTo(map);
  };
  new ResizeObserver(()=>map.invalidateSize({pan:false})).observe(byId("map"));

  // Only interpolate telemetry updates. Zoom and fit must move pins with the map.
  map.on("zoomstart",()=>markers.forEach(pin=>pin.getElement().classList.remove("moving")));
  function marker(k,v,active){
    let pin=markers.get(k);
    if(!v.point){
      pin?.remove();
      markers.delete(k);
      return;
    }
    if(!pin){
      pin=L.marker(v.point,{icon:L.divIcon({className:"marker",html:k,iconSize:[40,40]})})
        .bindTooltip(k).on("click",()=>choose(k)).addTo(map);
      markers.set(k,pin);
    }
    const node=pin.getElement();
    node.classList.toggle("moving",v.source==="SIMULATED" && pin.source===v.source && !pin.getLatLng().equals(v.point));
    pin.source=v.source;
    pin.setLatLng(v.point).setZIndexOffset(k===selected?500:0);
    node.classList.toggle("virtual",v.radio==="SIMULATED");
    node.classList.toggle("warning",!!active);
    node.classList.toggle("selected",k===selected);
    node.setAttribute("aria-label",k+" · "+v.radio+" · "+v.source);
    pin.setTooltipContent(k+" · "+v.radio+" · "+v.source);
  }

  function traffic({vehicles,pair}){
    const rows=pair.history.filter(r=>r.direction==="RX" &&
      (r.outcome==="RF VERIFIED" || r.outcome==="SIMULATED"));
    const seen=new Set(rows.map(r=>r.test_id));
    if(previous) for(const r of rows.reverse()){
      if(previous.has(r.test_id))continue;
      const sim=r.provenance==="SIMULATED", alert=r.signature==="VALID";
      const key=id=>sim?id:["A","B"].find(k=>vehicles[k].node===id);
      const a=key(r.source), b=key(r.dest);
      if(!vehicles[a] || !vehicles[b])continue;
      put("traffic",r.outcome+" · "+a+" → "+b+(alert?" · Signed alert":" · Text")+" · "+r.timestamp);
      const points=[vehicles[a].point,vehicles[b].point];
      if(points.every(Boolean) && !byId("map").hidden){
        const line=L.polyline(points,{interactive:false,weight:5,dashArray:sim?"6 9":"20 5",
          color:alert?"#ef4444":sim?"#a78bfa":"#0284c7",className:"delivery"}).addTo(map);
        setTimeout(()=>line.remove(),1500);
      }
    }
    previous=seen;
  }
  function choose(k){
    selected=k;
    if(!data)return;
    if(data.vehicles[k]?.point) map.panTo(data.vehicles[k].point,{animate:!motion.matches});
    render();
  }
  function render(){
    const {vehicles,pair}=data;

    put("ports",["A","B"].map(k=>k+(pair.nodes[k]?" ready":" offline")).join(" · "));
    const fleet=byId("fleet");
    for(const [k,v] of Object.entries(vehicles)){
      const n=pair.nodes[k], virtual=v.radio==="SIMULATED";
      const events=pair.history.filter(r=>r.provenance==="USB" && [r.source,r.dest].includes(v.node));
      const rx=events.find(r=>r.dest===v.node && r.direction==="RX");
      const alert=events.find(r=>r.dest===v.node && r.signature==="VALID" && r.outcome==="RF VERIFIED");
      const level=virtual?v.last?.level:alert?.payload.level;
      const age=Date.now()/1000-(virtual?v.last?.time:Date.parse(alert?.timestamp)/1000);
      const active=age<(v.last?.radio==="zigbee"?2.5:12.5) && level;
      const button=byId("choose"+k)||el("button",k);
      if(!button.id){
        button.id="choose"+k;
        button.onclick=()=>choose(k);
        fleet.append(button);
      }
      button.className=k===selected?"btn-primary":"";
      button.setAttribute("aria-pressed",k===selected);
      marker(k,v,active);
      if(k!==selected)continue;
      if(editing!==k){
        byId("alias").value=v.name;
        byId("position").value=v.source;
        byId("lat").value=v.source.startsWith("MAN")?v.point[0]:"";
        byId("lon").value=v.source.startsWith("MAN")?v.point[1]:"";
        editing=k;
      }
      byId("identity").replaceChildren(el("h2",v.name+" · "+v.model),el("b",v.radio+" · "+v.node),
        el("p",virtual?(v.available?"Available":"Offline"):(n?"USB protocol ready":"Disconnected")),
        el("p",v.source+" position "+(v.point?.map(x=>x.toFixed(5)).join(", ")||"")),
        el("p",virtual?(v.last?"Last SIMULATED send · "+v.last.kind+" · "+v.last.distance_cm+" cm · "+clockTime(v.last.time):"No scripted sends"):
          "Last RX · "+(rx?rx.timestamp+" · "+rx.outcome:"—")+" · RSSI "+(rx?.rssi??"—")+" · SNR "+(rx?.snr??"—")),
        el("p",virtual?"SIMULATED endpoint":"Last verified alert · "+(alert?"L"+level+" · HMAC valid · "+alert.timestamp:"—")),
        ...events.slice(0,2).map(r=>el("p",r.source+" → "+r.dest+" · "+r.outcome)));
    }
  }
  async function load(){
    const r=await api("/api/network/");
    if(r.ok){data=r.data;render();traffic(data);}
    else {
      put("identity","Network unavailable");
      markers.forEach(pin=>pin.remove());
      markers.clear();
      previous=data=null;
      put("ports","Unknown");
    }
  }
  byId("save").onclick=async()=>{
    const r=await api("/api/network/","POST",{vehicle:selected,name:byId("alias").value,source:byId("position").value,
      lat:byId("lat").valueAsNumber,lon:byId("lon").valueAsNumber});
    if(!r.ok)return toast(r.data.error,true);
    await load();
    show(true);fit();
  };
  repeat(load,2000);
})();
