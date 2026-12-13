// FlowState Line A preview: renders only what the server has streamed.
// No plant logic here: every number comes from the server-derived projection.
"use strict";

const $ = (id) => document.getElementById(id);
const S = {
  es: null, runId: null, cursor: 0, proj: null, feed: [], seen: new Set(),
  lastTick: 0, lastGoodSim: null, degraded: false, stale: false, pending: false,
};
const FEED_MAX = 200;
const STALE_AFTER_MS = 3000;

function el(tag, props, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else n.setAttribute(k, v);
  }
  for (const k of kids) if (k !== null && k !== undefined) n.append(k);
  return n;
}
const text = (id, v) => { $(id).textContent = v; };
const compact = (o, max = 140) => { const s = JSON.stringify(o); return s.length > max ? s.slice(0, max - 1) + "…" : s; };

// ------------------------------------------------------------------ connection

function setConn(label, kind) {
  const c = $("conn");
  c.textContent = label;
  c.className = `pill pill-${kind}`;
}

function setBanner(msg, kind, action) {
  const b = $("banner");
  if (!msg) { b.hidden = true; b.textContent = ""; return; }
  b.hidden = false;
  b.className = `banner ${kind === "warn" ? "warn" : ""}`;
  b.textContent = msg;
  if (action) b.append(el("button", { type: "button", text: action.label }), "");
  if (action) b.querySelector("button").addEventListener("click", action.onClick);
}

function markStale(reason) {
  S.stale = true;
  $("main").classList.add("is-stale");
  setBanner(`${reason} Numbers below are the last good values as of ${S.lastGoodSim || "—"} (simulated) and are not live.`, "warn");
}

function clearStale() {
  if (!S.stale) return;
  S.stale = false;
  $("main").classList.remove("is-stale");
  setBanner(null);
}

function connect(url) {
  if (S.es) S.es.close();
  S.degraded = false;
  setConn("Connecting…", "unknown");
  const es = new EventSource(url || "/api/stream");
  S.es = es;
  es.addEventListener("open", () => setConn("Live", "ok"));
  es.addEventListener("snapshot", (ev) => onSnapshot(JSON.parse(ev.data)));
  es.addEventListener("uns", (ev) => onUns(JSON.parse(ev.data)));
  es.addEventListener("tick", (ev) => onTick(JSON.parse(ev.data)));
  es.addEventListener("degraded", (ev) => { es.close(); onDegraded(JSON.parse(ev.data)); });
  es.addEventListener("error", () => {
    if (S.degraded || S.es !== es) return;
    setConn("Reconnecting…", "warn");
    markStale("Connection to the preview server lost; reconnecting.");
  });
}

function onSnapshot(d) {
  if (d.run_id !== S.runId) { S.feed = []; S.seen = new Set(); }
  S.runId = d.run_id;
  S.cursor = d.cursor;
  S.lastTick = performance.now();
  clearStale();
  setConn("Live", "ok");
  render(d.projection);
}

function onUns(d) {
  const e = d.envelope;
  if (e.run_id !== S.runId) return;                       // older run: ignore
  if (e.cursor <= S.cursor || S.seen.has(e.event_id)) return; // redelivery: never counted twice
  S.seen.add(e.event_id);
  S.cursor = e.cursor;
  const recv = new Date().toISOString();
  S.feed.unshift({ e, pub: d.published_wall, recv });
  if (S.feed.length > FEED_MAX) S.feed.length = FEED_MAX;
  text("recv-wall", recv);
  schedule();
}

function onTick(d) {
  const p = d.projection;
  if (p.run.run_id !== S.runId) return;
  S.lastTick = performance.now();
  clearStale();
  render(p);
}

function onDegraded(d) {
  S.degraded = true;
  setConn("Degraded", "bad");
  $("main").classList.add("is-stale");
  S.stale = true;
  setBanner(`Resume failed (${d.reason}). Last good as-of ${S.lastGoodSim || "—"} (simulated); numbers are not live.`,
    "bad", { label: "Load current run", onClick: () => { S.runId = null; S.cursor = 0; clearStale(); connect(); } });
}

setInterval(() => {
  if (!S.es || S.degraded || S.stale || S.es.readyState !== EventSource.OPEN) return;
  if (performance.now() - S.lastTick > STALE_AFTER_MS) markStale("No update from the preview server.");
}, 1000);

// ------------------------------------------------------------------ controls

async function control(body) {
  text("ctl-msg", "");
  try {
    const r = await fetch("/api/control", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    if (!r.ok) text("ctl-msg", (await r.json()).error || `Request failed (${r.status})`);
  } catch (err) {
    text("ctl-msg", `Server not reachable: ${err.message}`);
  }
}

document.querySelectorAll("[data-start]").forEach((b) =>
  b.addEventListener("click", () => control({ action: "start", path: b.dataset.start })));
$("pause").addEventListener("click", () => control({ action: "pause" }));
$("resume").addEventListener("click", () => control({ action: "resume" }));
$("reset").addEventListener("click", () => control({ action: "reset" }));
$("speed").addEventListener("change", (ev) => control({ action: "speed", speed: Number(ev.target.value) }));
$("withhold").addEventListener("click", (ev) => control({
  action: "withhold", topic: "lss/port-alder/assembly/cell-b/state",
  on: ev.currentTarget.getAttribute("aria-pressed") !== "true",
}));
$("drop").addEventListener("click", () => {
  if (S.es) S.es.close();
  setConn("Disconnected (simulated)", "bad");
  markStale("Disconnected (review check); reconnecting in 3 s.");
  const run = S.runId, cur = S.cursor;
  setTimeout(() => connect(`/api/stream?run_id=${encodeURIComponent(run)}&cursor=${cur}`), 3000);
});
$("bad-resume").addEventListener("click", () => {
  connect(`/api/stream?run_id=unknown-00000000&cursor=${S.cursor}`);
});

// ------------------------------------------------------------------ rendering

function schedule() {
  if (S.pending) return;
  S.pending = true;
  requestAnimationFrame(() => { S.pending = false; renderFeed(); });
}

const STATUS = {
  initial: ["Initial · clock frozen at 08:00", "info"], running: ["Running", "ok"],
  paused: ["Paused", "warn"], complete: ["Replay complete", "info"],
};
const READY = {
  no_incident: "No incident (no readiness projection in the stream)",
  pending: "Pending decision", at_risk: "At risk: no approved recovery", ready: "Ready",
  ready_on_time: "Ready on time", missed: "Missed cutoff", ready_late: "Ready late, cutoff missed",
  not_available: "Not available",
};

function render(p) {
  S.proj = p;
  S.lastGoodSim = p.run.sim_time;
  const r = p.run;
  text("sim-time", r.sim_time);
  text("run-label", r.label);
  text("run-id", r.run_id);
  text("cursor", String(r.cursor));
  const [st, kind] = STATUS[r.status] || [r.status, "unknown"];
  const rs = $("run-status");
  rs.textContent = st;
  rs.className = `pill pill-${kind}`;
  $("pause").disabled = r.status !== "running";
  $("resume").disabled = r.status !== "paused";
  $("speed").value = String(r.speed);
  $("withhold").setAttribute("aria-pressed", String(r.withheld.includes("lss/port-alder/assembly/cell-b/state")));

  const o = p.order;
  text("meet-text", `Port Alder seat plant (synthetic). Two assembly cells, Cell A and Cell B, build left-hand seat ` +
    `modules in OEM sequence. Shipment ${o.shipment} (order v${o.version}): ${o.qty} modules in ` +
    `${p.racks.length} racks (${p.racks.map((k) => k.rack).join(", ")}), dock lane ${o.lane}, readiness cutoff ${o.cutoff}.`);

  renderLines(p);
  text("released", `${o.released} / ${o.qty}`);
  text("remaining", String(o.remaining));
  const ar = p.at_risk;
  text("at-risk", ar.slots.length ? `${ar.open.length} open of ${ar.slots.length}` : "None derived");
  text("at-risk-detail", ar.slots.length
    ? `Derived by the replay's impact rules at ${ar.derived_at} from ${ar.cell} DOWN: slots ${ar.slots.join(", ")}.`
      + (ar.open.length ? ` Still open: ${ar.open.join(", ")}.` : " All now released.")
    : "No slot is marked at risk.");
  const racks = $("racks");
  racks.replaceChildren(...p.racks.map((k) => el("li", {},
    el("span", { text: k.rack }),
    el("progress", { max: String(k.total), value: String(k.filled), "aria-label": `${k.rack}: ${k.filled} of ${k.total} filled` }),
    el("span", { text: `${k.filled}/${k.total}${k.complete ? " ✓" : ""}` }))));

  const rd = p.readiness;
  const m = Math.trunc(rd.countdown_s / 60);
  text("countdown", rd.countdown_s > 0 ? `T−${m} min ${rd.countdown_s % 60 ? (rd.countdown_s % 60) + " s" : ""}`.trim()
    : rd.countdown_s === 0 ? "Cutoff now" : `Cutoff passed ${-m} min ago`);
  text("cutoff", `${rd.cutoff} · lane ${rd.lane}`);
  text("proj-ready", rd.projected_ready ? `${rd.projected_ready} (slack ${rd.projected_slack_min} min)` : "Not available");
  text("actual-ready", rd.actual_ready ? `${rd.actual_ready} (slack ${rd.slack_min} min)` : "Not yet");
  text("ready-status", READY[rd.status] || rd.status);
  text("proj-basis", rd.projection_basis ? `Projection: ${rd.projection_basis}.` : "");

  renderAlerts(p.alerts);
  renderStock(p);
  renderRetained(p.topics);
}

function lineClass(c) {
  if (c.freshness !== "fresh") return "s-stale";
  if (c.state === "DOWN") return "s-bad";
  if (c.state === "RUNNING") return "s-ok";
  return "s-warn";
}

function renderLines(p) {
  // Audience label "Line A"/"Line B"; the internal ID (CELL-A/CELL-B) is kept in data and shown as a hint.
  $("line-map").replaceChildren(...Object.entries(p.cells).map(([id, c]) => {
    const label = id.replace(/^CELL-/, "Line ");
    return el("article",
    { class: `line ${lineClass(c)}`, "aria-label": `${label}: ${c.display_state}`, "data-cell-id": id },
    el("h3", { text: label }),
    el("p", { class: "muted", text: `ID ${id}` }),
    el("p", { class: "state", text: c.display_state }),
    c.freshness !== "fresh" ? el("p", { text: `Last reported ${c.state} at ${c.source_ts}; not confirmed for ${c.age_s ?? "?"} s` }) : null,
    c.reason ? el("p", { text: `Reason: ${c.reason}` }) : null,
    el("p", { text: `Since ${c.source_ts} (${c.source})` }),
    el("p", { text: `Freshness: ${c.freshness}${c.age_s !== null ? ` (age ${c.age_s} s)` : ""}` }),
    el("p", { text: `Modules released this run: ${c.released_this_run}` }));
  }));
}

function renderAlerts(alerts) {
  const ul = $("alerts");
  if (!alerts.length) { ul.replaceChildren(el("li", { class: "empty", text: "No alerts." })); return; }
  ul.replaceChildren(...alerts.map((a) => el("li", { class: `sev-${a.severity}` },
    el("strong", { text: `${a.severity.toUpperCase()}: ${a.title}` }),
    el("div", { class: "meta", text: `Owner: ${a.owner} · since ${a.since}` }),
    el("div", { text: a.detail }),
    a.options && a.options.length ? el("ol", {}, ...a.options.map((x) =>
      el("li", { text: `${x.action} (${x.refs.join(", ")}): awaiting human decision, not chosen` }))) : null)));
}

function renderStock(p) {
  const st = p.stock;
  let note = `WMS stock as of the ${st.as_of} (the replay publishes no live stock topic). Released and held stock are never merged.`;
  if (st.binding_component) note += ` Binding component for the re-route: ${st.binding_component}.`;
  for (const w of st.scripted_reservations) note += ` Scripted reservation at ${w.at} (${w.approval_id}): ${Object.entries(w.items).map(([k, v]) => `${v} × ${k}`).join(", ")}.`;
  text("stock-note", note);
  $("stock-body").replaceChildren(...st.held_components.map((c) => el("tr", {},
    el("th", { scope: "row", text: c.component }), el("td", { text: String(c.available) }),
    el("td", { text: String(c.quarantine) }), el("td", { text: c.hold || "—" }), el("td", { text: String(c.reserved) }))));
  const holds = $("holds");
  holds.replaceChildren(...(p.holds.length ? p.holds.map((h) =>
    el("li", { text: `${h.hold} (${h.since}): ${h.items.join(", ")}, slots ${h.slots.join(", ")}, ${h.reason}` }))
    : [el("li", { class: "empty", text: "No QMS hold in the stream." })]));
}

function renderRetained(topics) {
  $("retained").replaceChildren(...Object.values(topics).map((t) => {
    const f = t.freshness;
    const fr = f.status === "event" ? "event (not retained)" :
      `${f.status}${f.age_s !== null ? ` (age ${f.age_s} s / max ${f.max_age_s} s)` : ""}${t.withheld ? " · withheld" : ""}`;
    return el("tr", {},
      el("td", {}, el("code", { text: t.topic }), t.listed_topic ? null : el("span", { class: "muted", text: " · replay record" })),
      el("td", { text: compact(t.payload) }), el("td", { text: t.source_ts }), el("td", { text: t.ingest_ts }),
      el("td", { text: fr }), el("td", { text: t.cursor === 0 ? "0 (initial snapshot)" : String(t.cursor) }));
  }));
}

function renderFeed() {
  $("feed").replaceChildren(...S.feed.map(({ e, pub, recv }) => el("tr", {},
    el("td", { text: String(e.cursor) }),
    el("td", {}, el("code", { text: e.topic }), el("div", { class: "muted", text: e.schema })),
    el("td", { text: e.quality }), el("td", { text: e.source_ts }), el("td", { text: e.ingest_ts }),
    el("td", { text: pub }), el("td", { text: recv }),
    el("td", {}, el("pre", { text: JSON.stringify(e.payload) })))));
}

connect();
