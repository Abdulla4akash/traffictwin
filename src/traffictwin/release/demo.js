"use strict";
// Every value, delta and trace comes from TrafficTwin. This page only formats them.
const byId = id => document.getElementById(id);
const {scenarios: [baseline, ...variations], signals} = JSON.parse(byId("payload").textContent);
const metrics = [
  ["task.completion.rate", "Task completion"],
  ["task.latency.p95_ms", "P95 task latency"],
  ["trip.duration.p95_s", "P95 trip time"],
  ["infra.queue_length.max", "Peak queue"]
];
const inputs = {
  "demand.multiplier": "Demand multiplier",
  "workload.birth_rate_multiplier": "Task arrival multiplier",
  "infrastructure.rsu_capacity_mode": "RSU capacity mode",
  "traffic.event_demand_multiplier": "Event demand multiplier",
  "traffic.event_type": "Event type",
  "traffic.duration_min": "Event duration (min)",
  "traffic.location": "Event location",
  "traffic.demand_profile": "Traffic profile",
  "preset_id": "Preset"
};
const descriptions = {
  stressed_demand: "More tasks arrive while roadside capacity is reduced.",
  under_offloading: "This example shifts the balance between computing in vehicles and offloading.",
  infrastructure_bottleneck: "Compare queue lengths when roadside processing capacity is limited.",
  mixed_fault: "Several pressures overlap. Compare the roadside queues and task completion.",
  partial_evidence: "This run lacks infrastructure, traffic and trip records. Missing measurements stay unavailable."
};
let current = variations[0];
const signalNames = ["RSU load", "Traffic speed", "Queue"];
let signal = signalNames[0];
let times = [];

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function row(id, field, ...cells) {
  const tr = element("tr");
  const label = element("th", field);
  label.scope = "row";
  tr.append(label, ...cells.map(value => element("td", value)));
  byId(id).append(tr);
}
const metric = (scenario, key) => scenario.metrics.find(item => item.key === key);
const number = (value, digits = 1) => value.toLocaleString("en-GB", {maximumFractionDigits: digits});
function format(item, delta = false) {
  const value = delta ? current.deltas[item?.key] : item?.value;
  if (!Number.isFinite(value)) return "Unavailable";
  const prefix = delta && value > 0 ? "+" : "";
  const ratio = ["fraction", "ratio"].includes(item.unit);
  if (ratio) return prefix + number(100 * value, delta ? 2 : 1) + (delta ? " pp" : "%");
  const unit = item.unit === "tasks" && Math.abs(value) === 1 ? "task" : item.unit;
  return prefix + number(value) + (!unit || unit === "count" ? "" : " " + unit);
}
function count(run) {
  const done = metric(run, "task.completed.count")?.value;
  const total = metric(run, "task.generated.count")?.value;
  return Number.isFinite(done) && Number.isFinite(total) ? done + " of " + total : "";
}
function showMetrics() {
  byId("metrics").replaceChildren();
  for (const [key, label] of metrics) {
    const item = metric(current, key);
    const value = format(item);
    const block = element("section", undefined, "stat");
    const ratio = key === "task.completion.rate";
    const reading = element("strong", value, value === "Unavailable" ? "unavailable" : "");
    const before = element("p", "Baseline ");
    before.append(element("b", format(metric(baseline, key))));
    if (ratio) before.append(element("span", count(baseline), "count"));
    const change = format(item, true);
    const detail = change === "Unavailable" ? "No comparable value" : change;
    block.append(element("h3", label), reading,
      element("span", (ratio ? count(current) + " · " : "") + detail), before);
    byId("metrics").append(block);
  }
  byId("warning").textContent = current.warnings.join(" ");
  byId("warning").hidden = current.warnings.length === 0;
  byId("data").replaceChildren();
  for (const item of baseline.metrics) {
    const other = metric(current, item.key);
    row("data", item.key, format(item), format(other), format(other, true));
  }
}

const inputValue = value => value == null ? "Not set" :
  (Number.isFinite(value) ? number(value, 5) : String(value).replaceAll("_", " "));
function showInputs() {
  byId("intro").textContent = descriptions[current.scenario_id];
  byId("inputs").replaceChildren();
  byId("all-changes").replaceChildren();
  for (const entry of current.changes) {
    row("all-changes", entry.path, inputValue(entry.baseline), inputValue(entry.variation));
  }
  const priority = Object.keys(inputs);
  const selected = priority.map(key => current.changes.find(e => e.path === key)).filter(Boolean);
  for (const item of selected.slice(0, 3)) {
    const group = element("div");
    group.append(element("dt", inputs[item.path]),
      element("dd", inputValue(item.baseline) + " → " + inputValue(item.variation)));
    byId("inputs").append(group);
  }
  byId("see-all").textContent = "Inspect all changes (" + current.changes.length + ") ↓";
  byId("sources").replaceChildren();
  for (const [key, label] of [
    ["run_id", "Run ID"], ["algorithm", "Profile"], ["random_seed", "Random seed"],
    ["validation", "Validation"], ["triggered_rules", "Rules triggered"],
    ["insufficient_rules", "Insufficient evidence"], ["fingerprint", "Bundle fingerprint"]
  ]) {
    const show = v => Array.isArray(v) ? (v.join(", ") || "None") : (v ?? "Unavailable");
    row("sources", label, show(baseline[key]), show(current[key]));
  }
}
function svg(tag, attrs, content) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  if (content !== undefined) node.textContent = content;
  return node;
}
function showChart() {
  const box = byId("chart");
  const series = [baseline.traces[signal], current.traces[signal]];
  const missing = series.some(points => !points.some(([, value]) => Number.isFinite(value)));
  byId("trace-body").hidden = missing;
  byId("missing").hidden = !missing;
  byId("series-name").textContent = current.name;
  byId("axis").textContent = signals[signal] + " · elapsed seconds";
  for (const button of byId("signals").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.textContent === signal));
  }
  if (missing) {
    times = [];
    showFrame();
    byId("missing").textContent = "This comparison needs " + signal.toLowerCase() +
      " readings for both runs. The variation has no samples for this trace.";
    return;
  }

  times = [...new Set(series.flat().map(([time]) => time))].sort((a, b) => a - b);
  const slider = byId("sample");
  slider.max = times.length - 1;
  const width = box.clientWidth;
  if (!width) return;
  const chart = svg("svg", {role: "img", "aria-label": signals[signal] + " over time for both runs. Use the slider to inspect each sample."});
  const max = Math.max(1, ...series.flat().map(([, v]) => v).filter(Number.isFinite));
  const step = signal === "RSU load" && max <= 100 ? 25 : Math.max(1, Math.ceil(max / 4));
  const x = time => 35 + (width - 49) * (time - times[0]) / (times.at(-1) - times[0] || 1);
  const y = value => 174 - 158 * value / (4 * step);
  for (let i = 0; i <= 4; i++) {
    const v = step * i;
    chart.append(svg("line", {x1:35, x2:width-14, y1:y(v), y2:y(v), class:"gridline"}));
    chart.append(svg("text", {x:25, y:y(v)+4, "text-anchor":"end"}, number(v)));
  }
  const stride = width < 350 ? 5 : 2;
  times.forEach((time, i) => {
    if (i % stride === 0 || i === times.length - 1) {
      chart.append(svg("text", {x:x(time), y:197, "text-anchor":"middle"}, number(time)));
    }
  });
  const chosen = times[Number(slider.value)];
  chart.append(svg("line", {x1:x(chosen),x2:x(chosen),y1:10,y2:174,class:"guide"}));
  const output = byId("reading");
  output.replaceChildren(element("b", number(chosen) + " s"));
  slider.setAttribute("aria-valuetext", number(chosen) + " seconds");
  series.forEach((points, i) => {
    const colour = i ? "var(--var)" : "var(--base)";
    const values = new Map(points);
    let path = "";
    let drawing = false;
    for (const time of times) {
      const value = values.get(time);
      if (!Number.isFinite(value)) { drawing = false; continue; }
      path += (drawing ? "L" : "M") + x(time) + " " + y(value);
      drawing = true;
    }
    chart.append(svg("path", {d:path,fill:"none",stroke:colour,"stroke-width":2.75,
      "stroke-linejoin":"round","stroke-dasharray":i ? "none" : "5 5"}));
    for (const [t, v] of points) {
      if (!Number.isFinite(v)) continue;
      const radius = t === chosen ? 5.5 : 3;
      const mark = i ? svg("circle",{cx:x(t),cy:y(v),r:radius})
        : svg("rect",{x:x(t)-radius,y:y(v)-radius,width:2*radius,height:2*radius,rx:1});
      mark.setAttribute("fill",colour);
      mark.setAttribute("stroke","var(--panel)");
      chart.append(mark);
    }
    const v = values.get(chosen);
    const unit = {"RSU load":"%", "Traffic speed":" m/s", "Queue":" tasks"}[signal];
    const text = Number.isFinite(v) ? number(v, 2) + (unit === " tasks" && v === 1 ? " task" : unit) : "Unavailable";
    output.append(element("span", (i ? current.name : "Baseline") + "  " + text));
  });
  box.replaceChildren(chart);
  const index = current.frames.findIndex(f => f.time === chosen);
  if (index >= 0) frameSlider.value = index;
  showFrame();
}

// The explorer and the workbench share recorded positions and precomputed event counts.
// Keep the chart in sync by matching timestamps, never by estimating a missing position.
let timer = null;
let bounds;
let firstIncident;
const frameSlider = byId("frame");
const frameIndex = () => Number(frameSlider.value);
function pause() {
  clearInterval(timer);
  timer = null;
  byId("play").textContent = frameIndex() === current.frames.length - 1 ? "Restart" : "Play";
}

function setFrame(index) {
  frameSlider.value = index;
  const point = current.frames[frameIndex()];
  const sample = times.indexOf(point.time);
  if (sample >= 0) {
    byId("sample").value = sample;
    showChart();
  } else {
    showFrame();
  }
}

function prepareReplay() {
  pause();
  const frames = current.frames;
  byId("replay").hidden = false;
  byId("run-name").textContent = current.name;
  byId("missing-replay").hidden = frames.length > 0;
  byId("player").hidden = !frames.length;
  if (!frames.length) return;
  frameSlider.max = frames.length - 1;
  const vehicles = frames.flatMap(f => f.vehicles);
  const selected = byId("vehicle");
  const keep = selected.value;
  const ids = [...new Set(vehicles.map(v => v.id))].sort();
  selected.replaceChildren(...ids.map(id => new Option(id, id)));
  if (ids.includes(keep)) selected.value = keep;
  bounds = ["x", "y"].map(axis => {
    const values = vehicles.map(v => v[axis]);
    return [Math.min(...values), Math.max(...values)];
  });
  firstIncident = frames.findIndex(f => f.incidents.length);
  byId("incident").hidden = firstIncident < 0;
  byId("end-time").textContent = number(frames.at(-1).time) + " s";
  byId("play").disabled = frames.length < 2;
}

function showFrame() {
  if (!current.frames.length) return;
  const i = frameIndex();
  const frame = current.frames[i];
  const selected = byId("vehicle").value;
  const vehicle = frame.vehicles.find(v => v.id === selected);
  byId("previous").disabled = i === 0;
  byId("next").disabled = i === current.frames.length - 1;
  if (byId("next").disabled || timer === null) pause();
  byId("at-time").textContent = number(frame.time) + " s";
  frameSlider.setAttribute("aria-valuetext", number(frame.time) + " seconds");
  byId("incident-name").textContent = frame.incidents.length ?
    "Active incident · " + frame.incidents.join(", ").replaceAll("_", " ") :
    number(frame.vehicles.length) + " recorded vehicle positions";
  byId("incident-name").classList.toggle("active", frame.incidents.length > 0);
  const speed = Number.isFinite(vehicle?.speed) ? number(vehicle.speed, 3) + " m/s" : "Speed unavailable";
  byId("vehicle-detail").textContent = vehicle ?
    [selected, "x " + number(vehicle.x, 3), "y " + number(vehicle.y, 3), speed, vehicle.lane ?? "Lane unavailable"].join("  ·  ") :
    selected + " has no recorded position for this sample.";
  const baselineFrame = baseline.frames.find(f => f.time === frame.time);
  byId("window-time").textContent = "Task events · " + number(Math.max(0, frame.time - 60)) + "–" + number(frame.time) + " s";
  byId("event-counts").replaceChildren();
  for (const [name, f] of [["Baseline", baselineFrame], [current.name, frame]]) {
    row("event-counts", name, f?.arrivals ?? "—", f?.completions ?? "—");
  }
  const box = byId("plane");
  const w = box.clientWidth;
  if (!w) return;
  const [[left, right], [bottom, top]] = bounds;
  const x = value => 24 + (w - 48) * (value - left) / (right - left || 1);
  const y = value => 154 - 130 * (value - bottom) / (top - bottom || 1);
  const scene = svg("svg", {role:"img", "aria-label":frame.vehicles.length +
    " recorded positions at " + frame.time + " seconds. Use Follow vehicle for individual readings."});
  for (let tick = 0; tick <= 4; tick++) {
    const v = left + tick * (right - left) / 4;
    scene.append(svg("line", {x1:x(v),x2:x(v),y1:8,y2:170,stroke:"#314A60"}));
    scene.append(svg("text", {x:x(v),y:190,"text-anchor":"middle"}, number(v, 2)));
  }
  const previous = new Map((current.frames[i-1]?.vehicles ?? []).map(v => [v.id, v]));
  for (const v of frame.vehicles) {
    const colour = v.id === selected ? "#FFD478" : "#55DCC5";
    const prior = previous.get(v.id);
    if (prior) scene.append(svg("line", {
      x1:x(prior.x), x2:x(v.x), y1:y(prior.y), y2:y(v.y), stroke:colour,
      "stroke-width":3, opacity:.46, "stroke-linecap":"round"
    }));
    const marker = svg("g", {transform:"translate(" + x(v.x) + " " + y(v.y) + ")"});
    marker.append(svg("title", {}, v.id + " · x " + v.x + " · y " + v.y));
    if (v.id === selected) marker.append(svg("circle", {r:12,stroke:colour,fill:"none","stroke-width":1.5}));
    marker.append(svg("rect", {x:-8,y:-4,width:16,height:8,rx:3,fill:colour}));
    marker.append(svg("rect", {x:-3,y:-3,width:6,height:6,rx:1.4,fill:"#152C41"}));
    scene.append(marker);
  }
  box.replaceChildren(scene);
}
byId("vehicle").addEventListener("change", showFrame);
frameSlider.addEventListener("input", () => { pause(); setFrame(frameIndex()); });
byId("play").addEventListener("click", () => {
  if (timer !== null) { pause(); return; }
  if (frameIndex() === current.frames.length - 1) setFrame(0);
  byId("play").textContent = "Pause";
  timer = setInterval(() => setFrame(frameIndex() + 1), 1200);
});
byId("previous").addEventListener("click", () => { pause(); setFrame(frameIndex() - 1); });
byId("next").addEventListener("click", () => { pause(); setFrame(frameIndex() + 1); });
byId("incident").addEventListener("click", () => { pause(); setFrame(firstIncident); });
document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") pause(); });

function render() {
  current = variations[byId("scenario").selectedIndex];
  showMetrics();
  showInputs();
  prepareReplay();
  showChart();
}
for (const item of variations) byId("scenario").add(new Option(item.name, item.scenario_id));
for (const label of signalNames) {
  const button = element("button", label);
  button.addEventListener("click", () => { signal = label; showChart(); });
  byId("signals").append(button);
}
byId("scenario").addEventListener("change", render);
byId("see-all").addEventListener("click", () => { byId("all-inputs").open = true; });
byId("sample").addEventListener("input", () => { pause(); showChart(); });
byId("chart").addEventListener("pointermove", event => {
  if (event.pointerType !== "mouse" || timer !== null || !times.length) return;
  const bounds = byId("chart").getBoundingClientRect();
  const position = (event.clientX - bounds.x - 35) / (bounds.width - 49);
  const time = times[0] + position * (times.at(-1) - times[0]);
  const closest = times.reduce((a, b) => Math.abs(b - time) < Math.abs(a - time) ? b : a);
  const slider = byId("sample");
  if (+slider.value !== times.indexOf(closest)) {
    slider.value = times.indexOf(closest);
    showChart();
  }
});
window.addEventListener("resize", showChart);
render();
