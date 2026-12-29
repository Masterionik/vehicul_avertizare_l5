repeat(async () => {
  const r = await api("/api/sensors/history/?seconds=30&limit=100");
  const rows = r.ok ? r.data.rows.reverse() : [];
  const svg = byId("distance-chart");
  svg.replaceChildren();
  let pen = "M", path = "", count = 0;
  for (const [i,row] of rows.entries()) {
    if (!row.valid || row.source !== lastGood?.output_source) { pen = "M"; continue; }
    count++;
    path += pen + (300*i/Math.max(1,rows.length-1)) + " " + (58-row.distance_cm*56/400);
    pen = "L";
  }
  const line = document.createElementNS(svg.namespaceURI,"path");
  line.setAttribute("d",path);
  line.setAttribute("fill","none");
  line.setAttribute("stroke","var(--accent)");
  line.setAttribute("stroke-width","2");
  svg.append(line);
  put("history", count ? lastGood.output_source + " · " + count + " valid samples · 0–400 cm" : "No matching samples");
}, 2000);
