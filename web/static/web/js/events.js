"use strict";
(()=>{
  let rows=[],visible=[];
  const filters=["vehicle","kind","level","source"].map(key=>{
    const f=el("select");
    f.name=key;
    f.add(new Option("All "+key,""));
    byId("filters").append(f);
    return f;
  });
  function render(){
    const since=Number(byId("within").value);
    visible=rows.filter(r=>(!since || Date.now()/1000-r.time<since) && filters.every(f=>
      !f.value || f.value===r[f.name] || (f.name==="vehicle" && f.value===r.target)))
      .map(r=>[new Date(r.time*1000).toISOString(),r.vehicle+(r.target?" → "+r.target:""),r.kind,r.level,r.source,r.detail]);
    byId("history").replaceChildren(...visible.map(row=>{
      const tr=el("tr");
      row.forEach(v=>tr.append(el("td",v)));
      return tr;
    }));
    if(!visible.length)byId("history").insertRow().insertCell().textContent="No events";
  }
  byId("filters").onchange=render;
  byId("csv").onclick=async()=>{
    if(!(await api("/api/access/token/","POST",{})).ok)return toast("Check dashboard access",true);
    const csv=["UTC,Vehicle,Type,Level,Source,Detail",...visible.map(row=>row.map(v=>
      '"'+String(v).replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"').join(","))].join("\r\n");
    const a=el("a");
    a.href=URL.createObjectURL(new Blob([csv],{type:"text/csv"}));
    a.download="events.csv";
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  repeat(async()=>{
    const r=await api("/api/network/");
    rows=r.data.events||[];
    for(const f of filters)for(const value of new Set(rows.flatMap(e=>f.name==="vehicle"?[e.vehicle,e.target]:[e[f.name]])))
      if(value && ![...f.options].some(o=>o.value===value))f.add(new Option(value,value));
    render();
  },2000);
})();
