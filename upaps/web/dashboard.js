"use strict";
const byId = id => document.getElementById(id);
let groups = [];
function node(tag, value) {
  const element = document.createElement(tag);
  if (value !== undefined) element.textContent = String(value);
  return element;
}
function render() {
  const mode = byId("mode").value;
  const selected = groups.filter(row => mode === "all" || row.mode === mode);
  const counts = new Map();
  let all = 0, success = 0;
  for (const row of selected) {
    counts.set(row.operation, (counts.get(row.operation) || 0) + row.count);
    all += row.count;
    if (row.outcome === "success") success += row.count;
  }
  byId("success").textContent = all ? (100 * success / all).toFixed(1) + "%" : "—";
  const sorted = [...counts].sort((a,b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const bars = byId("bars"); bars.replaceChildren();
  for (const [operation,count] of sorted) {
    const row = node("div"); row.className="bar-row";
    const meter = node("progress"); meter.max = sorted[0][1]; meter.value = count;
    meter.setAttribute("aria-label", operation + " count");
    row.append(node("span",operation),meter,node("span",count)); bars.append(row);
  }
  const body = byId("rows"); body.replaceChildren();
  for (const item of selected) {
    const row = node("tr");
    for (const value of [item.operation,item.mode,item.outcome,item.count,item.average_ms]) row.append(node("td",value));
    body.append(row);
  }
}
byId("mode").addEventListener("change", render);
byId("access").addEventListener("submit", async event => {
  event.preventDefault();
  byId("status").textContent = "Loading aggregate metrics…";
  const token = byId("token").value;
  byId("token").value = "";
  try {
    const result = await fetch("/api/metrics", {headers:{Authorization:"Bearer " + token},cache:"no-store"});
    if (!result.ok) throw new Error("Request rejected");
    const data = await result.json();
    groups = data.groups;
    byId("processed").textContent = data.processed;
    byId("pending").textContent = data.pending;
    render();
    byId("status").textContent = data.notice;
  } catch {
    groups = [];
    byId("processed").textContent = "—";
    byId("pending").textContent = "—";
    render();
    byId("status").textContent = "Unable to load metrics. Check your token and storage service.";
  }
});
