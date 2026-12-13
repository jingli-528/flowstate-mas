// FlowState shared-world dashboard. Renders only what /api/world/stream sends: a snapshot,
// then each event once and a tick with the run clock and the server-derived view.
// No scenario logic here, no future data, text-only DOM writes.
"use strict";

const $ = (id) => document.getElementById(id);
const LEVEL = { ok: "pill-ok", bad: "pill-bad", warn: "pill-warn", info: "pill-info", unknown: "pill-unknown" };
let meta = null;
let es = null;
let runId = null;

function el(tag, txt, cls) {
  const n = document.createElement(tag);
  if (txt !== undefined && txt !== null) n.textContent = String(txt);
  if (cls) n.className = cls;
  return n;
}
const pillEl = (txt, lvl) => el("span", txt, `pill ${LEVEL[lvl] || ""}`);
const dash = (v) => (v === undefined || v === null || v === "" ? "—" : v);

function kv(id, pairs) {
  const dl = $(id);
  dl.replaceChildren();
  for (const [k, v] of pairs) {
    const d = el("div");
    d.append(el("dt", k), el("dd", dash(v)));
    dl.append(d);
  }
}

function row(cells) {
  const tr = el("tr");
  for (const c of cells) {
    const td = el("td");
    if (c && typeof c === "object") td.append(c);
    else td.textContent = String(dash(c));
    tr.append(td);
  }
  return tr;
}

// ---- controls
function fillResponses() {
  const inj = $("inj").value;
  const ok = new Set(meta.pairs.filter((p) => p[0] === inj).map((p) => p[1]));
  for (const o of $("resp").children) o.disabled = !ok.has(o.value);
  if (!ok.has($("resp").value)) $("resp").value = "no_action";
}

async function control(body) {
  $("ctl-msg").textContent = "";
  try {
    const r = await fetch("/api/world/control", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    const out = await r.json();
    if (!r.ok) throw new Error(out.error || `HTTP ${r.status}`);
  } catch (err) {
    $("ctl-msg").textContent = `Control failed: ${err.message}`;
  }
}

async function init() {
  const r = await fetch("/api/world/meta", { headers: { Accept: "application/json" } });
  meta = await r.json();
  for (const [sel, src] of [["inj", meta.injections], ["resp", meta.responses]]) {
    for (const [k, label] of Object.entries(src)) {
      const o = el("option", label);
      o.value = k;
      $(sel).append(o);
    }
  }
  for (const s of meta.speeds) {
    const o = el("option", `${s}× (${s / 60} sim min / s)`);
    o.value = String(s);
    $("speed").append(o);
  }
  fillResponses();
  $("inj").addEventListener("change", fillResponses);
  $("start").addEventListener("click", () => control({ action: "start", injection: $("inj").value, response: $("resp").value }));
  for (const a of ["pause", "resume", "reset"]) $(a).addEventListener("click", () => control({ action: a }));
  $("speed").addEventListener("change", () => control({ action: "speed", speed: Number($("speed").value) }));
  connect();
}

// ---- stream
function connect() {
  if (es) es.close();
  es = new EventSource("/api/world/stream");
  es.addEventListener("open", () => { $("conn").textContent = "Live (simulated)"; $("conn").className = "pill pill-ok"; });
  es.addEventListener("error", () => { $("conn").textContent = "Reconnecting…"; $("conn").className = "pill pill-warn"; });
  es.addEventListener("snapshot", (m) => {
    const d = JSON.parse(m.data);
    $("banner").hidden = true;
    if (d.run.run_id !== runId) {
      $("inj").value = d.run.injection;
      fillResponses();
      $("resp").value = d.run.response;
    }
    runId = d.run.run_id;
    $("feed-body").replaceChildren();
    for (const e of d.events) addEvent(e);
    render(d.run, d.view);
  });
  es.addEventListener("world", (m) => addEvent(JSON.parse(m.data)));
  es.addEventListener("tick", (m) => {
    const d = JSON.parse(m.data);
    if (d.run.run_id === runId) render(d.run, d.view);
  });
  es.addEventListener("degraded", (m) => {
    const d = JSON.parse(m.data);
    $("banner").textContent = `Feed resume failed (${d.reason}); reloading a fresh snapshot.`;
    $("banner").hidden = false;
    es.close();
    setTimeout(connect, 1000);
  });
}

function addEvent(e) {
  const body = $("feed-body");
  const tr = row([e.cursor, e.t, e.type, e.subject, e.source, el("code", e.id)]);
  body.insertBefore(tr, body.firstChild || null);
  while (body.children.length > 300) body.removeChild(body.lastChild);
}

// ---- render
const STATUS = { running: "ok", complete: "ok", stopped: "bad", down: "bad", scheduled: "info" };

function renderOutbound(stateId, detailsId, lineId, out, projection) {
  const ready = out.projected_ready;
  $(stateId).textContent = out.ready_at ? `Ready ${out.ready_at} (${out.ready_at <= out.cutoff ? "on time" : "late"})`
    : out.status === "cutoff_missed" ? `Cutoff missed: ${out.short_at_cutoff} unfinished`
      : ready ? `Projected ${ready} (${out.projected_on_time ? "before" : "after"} cutoff)` : "No ready time projected";
  kv(detailsId, [["Line", lineId], ["Load", `${out.id} → ${out.customer}`], ["Qty", out.qty],
                 ["Trailer", out.trailer], ["Cutoff", out.cutoff], ["Projected ready", ready],
                 ["Actual ready", out.ready_at], ["Status", out.status],
                 ["Projected run-out", projection.runout_at || "None projected"]]);
}

function render(run, v) {
  $("as-of").textContent = run.as_of;
  $("run-status").textContent = `Run ${run.status}`;
  $("run-status").className = `pill ${LEVEL[{ running: "ok", paused: "warn", ended: "info" }[run.status] || "unknown"]}`;
  kv("run-kv", [["Injection", meta ? meta.injections[run.injection] : run.injection],
                ["Response", meta ? meta.responses[run.response] : run.response],
                ["Demo window", `${run.start}–${run.end}`], ["Speed", `${run.speed}×`],
                ["Events delivered", run.delivered], ["Run ID", run.run_id]]);
  $("speed").value = String(run.speed);

  const map = $("line-map");
  map.replaceChildren();
  for (const l of v.lines) {
    const box = el("div", null, "line");
    if (l.role === "line") {
      box.className = `line s-${STATUS[l.status] === "bad" ? "bad" : STATUS[l.status] === "ok" ? "ok" : "warn"}`;
      box.append(el("h3", `${l.id} · ${l.site}`), el("p", l.status.toUpperCase(), "state"),
                 el("p", `${l.product}: ${l.produced} / ${l.plan_qty} built`), el("p", `Usable stock ${l.usable_stock}`));
    } else {
      box.className = "line s-ok";
      box.append(el("h3", `${l.id} · sister plant`), el("p", `Spare ${l.spare}`, "state"),
                 el("p", `On hand ${l.on_hand}, reserve ${l.reserve} (never sent)`));
      for (const c of l.commitments) {
        const p = el("p", `Commitment ${c.id}: ${c.qty} to ${c.customer} at ${c.ship_at} on ${c.trailer} `);
        p.append(pillEl(c.state === "kept" ? "Kept" : "At risk", c.state === "kept" ? "ok" : "bad"));
        box.append(p);
      }
    }
    map.append(box);
  }

  kv("wo-kv", v.work_orders.map((wo) => [
    `${wo.id} · ${wo.line}`,
    `${wo.plan_qty} ${wo.product} · ${wo.produced} built · ${wo.remaining} remaining · ${wo.rate_per_h}/h from ${wo.start} · ${wo.ships_on} by ${wo.cutoff}`,
  ]));

  const o = v.outbound;
  renderOutbound("ready-state", "out-kv", v.work_order.line, o, v.projection);
  const b = v.line_b;
  renderOutbound("lineb-state", "lineb-kv", b.line.id, b.outbound, b.projection);

  const imp = v.impact;
  $("impact-state").textContent = imp ? `Impact derived ${imp.t}: ${imp.cause}` : "No impact known";
  $("impact-state").className = `pill ${imp ? LEVEL.bad : LEVEL.unknown}`;
  const dl = (d) => (d ? `${d.at} (${d.option})` : imp ? "None feasible" : "Not known yet");
  kv("impact-kv", imp
    ? [["Cause", imp.cause], ["Run-out", imp.runout_at || "None projected"], ["Shortage", imp.shortage],
       ["Subject", imp.load || imp.line], ["Delay (min)", imp.delay_min], ["Held qty", imp.held_qty],
       ["Approve by: no line stop", dl(v.deadlines.no_stop)], ["Approve by: on-time delivery", dl(v.deadlines.delivery)],
       ["Evidence", imp.evidence.join(", ")]]
    : [["Status", "No disruption signal seen up to this time"], ["Run-out", "Not known yet"],
       ["Approve by: no line stop", "Not known yet"], ["Approve by: on-time delivery", "Not known yet"]]);

  const tb = $("options-body");
  const assumedAt = v.options_basis?.approve_at;
  $("options-basis").textContent = assumedAt
    ? `Response forecasts assume approval at ${assumedAt}, using evidence available then.`
    : imp ? `No-action forecast based on evidence at ${imp.t}.` : "No projection yet";
  tb.replaceChildren();
  for (const op of v.options) {
    const repair = op.kind === "line_repair";
    const svc = repair ? `${op.line} repair (synthetic): ${op.repair_min} min repair + ${op.verify_min} min verification`
      : op.service ? `${op.level} · ${op.provider} · ${op.trailer}` : "—";
    const sister = Object.entries(op.commitments).filter(([k]) => k.startsWith("OC-")).map(([, st]) => st)[0];
    tb.append(row([op.option === "no_action" ? "No action" : op.option, svc, repair ? "—" : op.qty,
                   repair ? `Resumes ${op.resume_at}` : op.usable_at,
                   op.deadlines.no_stop || (op.option === "no_action" ? "—" : "Not feasible"),
                   op.deadlines.delivery || (op.option === "no_action" ? "—" : "Not feasible"),
                   op.stop_min, op.staged_at || "Outside demo window", pillEl(op.on_time ? "Yes" : "No", op.on_time ? "ok" : "bad"),
                   op.short_at_cutoff, op.short_qty,
                   sister ? pillEl(sister === "kept" ? "Kept" : "At risk", sister === "kept" ? "ok" : "bad") : "—"]));
  }
  if (v.options.length < 2) {
    tb.append(row([imp ? "Only the no-action projection applies to this signal; no scripted response is evaluated"
                       : "No options until an impact is derived"]));
  }
  const ap = v.approval;
  const pr = ap && ap.projected;
  $("approval").textContent = !ap ? "No approval recorded."
    : ap.kind === "line_repair"
      ? `Scripted approval (simulation only) at ${ap.t}: ${ap.option} on ${ap.line}, ${ap.repair_min} min repair + ${ap.verify_min} min verification (synthetic assumption). Executed ${ap.executed_at}. At execution: forecast resume ${ap.resume_at}, outbound ready ${dash(pr.staged_at)} (${pr.on_time ? "before" : "after"} cutoff), ${pr.short_at_cutoff} not built by cutoff. Options above were projected at ${ap.decision_projection_at}.`
      : `Scripted approval (simulation only) at ${ap.t}: ${ap.option}, ${ap.qty} via ${ap.service}. Executed ${ap.executed_at}. Parts forecast usable ${dash(ap.usable_at)} at execution. Options above were projected at ${ap.decision_projection_at}.`;

  const sup = $("suppliers");
  sup.replaceChildren();
  for (const s of v.suppliers) {
    const extra = [s.lot && `lot ${s.lot}`, s.available_qty !== undefined && `${s.available_qty} available`,
                   s.approved && "approved", s.proven && "proven"].filter(Boolean).join(", ");
    sup.append(el("li", `${s.id} (Tier ${s.tier}, ${s.item})${extra ? `: ${extra}` : ""}`));
  }

  const lb = $("loads-body");
  lb.replaceChildren();
  for (const l of v.loads) {
    const stages = Object.entries(l.stages).map(([k, t]) => `${k} ${t}`).join(" → ");
    lb.append(row([el("code", l.id), `${l.direction} ${l.role}`, `${l.source} → ${l.to}`, l.qty,
                   `${l.provider} · ${l.service} (${l.level}) · ${l.trailer}`,
                   pillEl(l.status, { held: "bad", ready: "ok", staged: "ok", cutoff_missed: "bad" }[l.status] || "info"),
                   l.delayed_min ? `${l.eta} (+${l.delayed_min} min)` : l.eta,
                   [l.booked_at && `booked ${l.booked_at}`, stages].filter(Boolean).join(" → ") || "Not started"]));
  }
}

init().catch((err) => { $("ctl-msg").textContent = `Could not load dashboard: ${err.message}`; });
